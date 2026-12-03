from datetime import date

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from data_sap.models import OrdenSap

from .models import CaracteristicaSubcomponente, Equipo, EventoInspeccion

CUMPLE_VALIDOS = {c.value for c in EventoInspeccion.Cumple}
SECCION_POR_DEFECTO = "ACTIVIDADES DE INSPECCIÓN"

# Este formulario solo trabaja con OT cuya clasificación usa esta pauta
# (tipos_pauta.id_pauta = 2: CP01 principal inferior).
PAUTA_FORMULARIO = 2


def ordenes_del_formulario():
    return (OrdenSap.objects
            .filter(id_tipo_ot__pauta_id=PAUTA_FORMULARIO)
            .select_related("id_tipo_ot__pauta", "id_tipo_ot__equipo"))


def _leer_fecha(texto):
    try:
        return date.fromisoformat(texto or "")
    except ValueError:
        return None


def resultado_subcomponente(valores, total_caracteristicas):
    """Regla acordada: un NO en cualquier característica => el subcomponente no cumple."""
    marcados = [v for v in valores if v]
    if len(marcados) < total_caracteristicas:
        return "INCOMPLETA"
    if "NO" in marcados:
        return "NO"
    if "SI" in marcados:
        return "SI"
    return "NA"


@login_required
def seleccionar_inspeccion(request):
    """Paso 1: elige la fecha. Paso 2: elige la OT de esa fecha y el equipo.

    Solo se listan OT cuya clasificación tiene la pauta PAUTA_FORMULARIO.
    """
    base = ordenes_del_formulario()
    fechas = list(base.order_by("-fecha").values("fecha").annotate(cantidad=Count("id_ot")))

    # Fecha elegida (?fecha=aaaa-mm-dd); por defecto la más reciente con OT
    fecha = _leer_fecha(request.POST.get("fecha") or request.GET.get("fecha"))
    if fecha is None and fechas:
        fecha = fechas[0]["fecha"]
    ordenes = list(base.filter(fecha=fecha).order_by("numero_sap")) if fecha else []

    equipos = Equipo.objects.select_related("area").order_by("id_equipo")
    con_pauta = set(
        CaracteristicaSubcomponente.objects.values_list(
            "subcomponente__componente__equipo_id", flat=True
        ).distinct()
    )

    if request.method == "POST":
        id_ot = request.POST.get("ot", "")
        id_equipo = request.POST.get("equipo", "")
        if not (id_ot.isdigit() and id_equipo.isdigit()):
            messages.error(request, "Selecciona una OT y un equipo.")
        elif not base.filter(pk=id_ot).exists():
            messages.error(request, "La OT elegida no corresponde a esta pauta.")
        else:
            return redirect("formularios_inspecciones:pauta", id_ot=id_ot, id_equipo=id_equipo)

    return render(request, "formularios_inspecciones/seleccionar.html", {
        "fechas": fechas,
        "fecha": fecha,
        "ordenes": ordenes,
        "equipos": [(e, e.id_equipo in con_pauta) for e in equipos],
    })


def _armar_pauta(equipo, eventos, valores_post=None, errores=None):
    """Arma la estructura de filas (una por viñeta) con los rowspan del formato PDF."""
    valores_post = valores_post or {}
    errores = errores or {}
    componentes = (
        equipo.componentes.order_by("id_componente")
        .prefetch_related("subcomponentes__caracteristicas")
    )

    secciones = []
    numero = 0
    total_caracteristicas = 0
    total_marcados = 0

    for comp in componentes:
        subcomponentes = [
            (sub, list(sub.caracteristicas.all()))
            for sub in comp.subcomponentes.order_by("id_subcomponente")
        ]
        subcomponentes = [(s, cs) for s, cs in subcomponentes if cs]
        if not subcomponentes:
            continue  # p. ej. Polines: no es checklist

        numero += 1
        filas_comp = []
        for sub, caracteristicas in subcomponentes:
            filas_sub = []
            for car in caracteristicas:
                ev = eventos.get(car.id_caracteristica)
                if car.id_caracteristica in valores_post:
                    v = valores_post[car.id_caracteristica]
                else:
                    v = {
                        "cumple": ev.cumple if ev else "",
                        "observacion": (ev.observacion or "") if ev else "",
                        "aviso": (ev.num_aviso or "") if ev else "",
                    }
                filas_sub.append({
                    "caracteristica": car,
                    "evento": ev,
                    "valor": v,
                    "errores": errores.get(car.id_caracteristica, []),
                })
            res = resultado_subcomponente([f["valor"]["cumple"] for f in filas_sub], len(filas_sub))
            filas_sub[0].update(primera_sub=True, subcomponente=sub,
                                rowspan_sub=len(filas_sub), resultado=res)
            total_caracteristicas += len(filas_sub)
            total_marcados += sum(1 for f in filas_sub if f["valor"]["cumple"])
            filas_comp.extend(filas_sub)

        filas_comp[0].update(primera_comp=True, componente=comp,
                             numero=numero, rowspan_comp=len(filas_comp))

        titulo = (comp.clasificacion or "").strip().upper() or SECCION_POR_DEFECTO
        if not secciones or secciones[-1]["titulo"] != titulo:
            secciones.append({"titulo": titulo, "filas": []})
        secciones[-1]["filas"].extend(filas_comp)

    return secciones, total_caracteristicas, total_marcados


@login_required
def pauta_inspeccion(request, id_ot, id_equipo):
    ot = get_object_or_404(OrdenSap.objects.select_related("id_tipo_ot__pauta", "id_tipo_ot__equipo"), pk=id_ot)
    if ot.id_tipo_ot.pauta_id != PAUTA_FORMULARIO:
        messages.error(request, f"La OT {ot.numero_sap} no corresponde a esta pauta "
                                "(su clasificación no tiene la pauta del formulario).")
        return redirect("formularios_inspecciones:seleccionar")
    equipo = get_object_or_404(Equipo.objects.select_related("area"), pk=id_equipo)

    caracteristicas = list(
        CaracteristicaSubcomponente.objects.filter(subcomponente__componente__equipo=equipo)
    )
    eventos = {
        e.caracteristica_id: e
        for e in EventoInspeccion.objects.filter(ot=ot, caracteristica__in=caracteristicas)
    }

    if request.method == "POST":
        validador_imagen = forms.ImageField(required=False)
        valores_post, errores, a_guardar = {}, {}, []

        for car in caracteristicas:
            i = car.id_caracteristica
            cumple = request.POST.get(f"cumple_{i}", "")
            obs = request.POST.get(f"obs_{i}", "").strip()
            aviso = request.POST.get(f"aviso_{i}", "").strip()
            imagen = request.FILES.get(f"img_{i}")
            borrar = request.POST.get(f"borrar_img_{i}") == "1"
            valores_post[i] = {"cumple": cumple, "observacion": obs, "aviso": aviso}

            err = []
            if cumple and cumple not in CUMPLE_VALIDOS:
                err.append("Valor de 'cumple' no válido.")
            if not cumple and (obs or aviso or imagen):
                err.append("Marca SI, NO o N/A antes de agregar observación, aviso o imagen.")
            if cumple == "NO" and not obs:
                err.append("Si no cumple, describe el hallazgo en la observación.")
            if aviso and not (aviso.isdigit() and len(aviso) <= 12):
                err.append("El N° de aviso debe tener solo dígitos (máx. 12).")
            if imagen:
                try:
                    imagen = validador_imagen.clean(imagen)
                except ValidationError:
                    err.append("El archivo adjunto no es una imagen válida.")
            if err:
                errores[i] = err
            elif cumple:
                a_guardar.append((car, cumple, obs, aviso, imagen, borrar))

        if errores:
            messages.error(
                request,
                f"No se guardó nada: hay {len(errores)} punto(s) con errores (marcados en rojo). "
                "Si habías adjuntado imágenes, vuelve a seleccionarlas.",
            )
            secciones, total, marcados = _armar_pauta(equipo, eventos, valores_post, errores)
            return render(request, "formularios_inspecciones/pauta.html", {
                "ot": ot, "equipo": equipo, "secciones": secciones,
                "total": total, "marcados": marcados,
            }, status=400)

        archivos_a_borrar = []
        with transaction.atomic():
            for car, cumple, obs, aviso, imagen, borrar in a_guardar:
                ev = eventos.get(car.id_caracteristica) or EventoInspeccion(ot=ot, caracteristica=car)
                ev.cumple = cumple
                ev.observacion = obs or None
                ev.num_aviso = aviso or None
                ev.usuario = request.user
                if (imagen or borrar) and ev.imagen:
                    archivos_a_borrar.append(ev.imagen.name)
                    ev.imagen = None
                if imagen:
                    ev.imagen = imagen
                ev.save()
            transaction.on_commit(lambda: [
                EventoInspeccion._meta.get_field("imagen").storage.delete(n)
                for n in archivos_a_borrar
            ])

        messages.success(request, f"Inspección guardada: {len(a_guardar)} punto(s) registrados.")
        return redirect(reverse("formularios_inspecciones:pauta", args=[ot.id_ot, equipo.id_equipo]))

    secciones, total, marcados = _armar_pauta(equipo, eventos)
    return render(request, "formularios_inspecciones/pauta.html", {
        "ot": ot, "equipo": equipo, "secciones": secciones,
        "total": total, "marcados": marcados,
        "hay_eventos": bool(eventos),
    })
