from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .models import Equipo, EventoInspeccion, LimitePermisible, OrdenSap

CUMPLE_VALIDOS = {c.value for c in EventoInspeccion.Cumple}
SECCION_POR_DEFECTO = "ACTIVIDADES DE INSPECCIÓN"


def resultado_caracteristica(valores, total_limites):
    """Regla acordada: un NO en cualquier viñeta => la característica no cumple."""
    marcados = [v for v in valores if v]
    if len(marcados) < total_limites:
        return "INCOMPLETA"
    if "NO" in marcados:
        return "NO"
    if "SI" in marcados:
        return "SI"
    return "NA"


@login_required
def seleccionar_inspeccion(request):
    """Elige la OT y el equipo; redirige a la pauta correspondiente."""
    ordenes = OrdenSap.objects.select_related("tipo_ot__pauta").all()
    equipos = Equipo.objects.select_related("area").order_by("id_equipo")
    con_pauta = set(
        LimitePermisible.objects.values_list(
            "caracteristica__componente__equipo_id", flat=True
        ).distinct()
    )

    if request.method == "POST":
        id_ot = request.POST.get("ot")
        id_equipo = request.POST.get("equipo")
        if id_ot and id_equipo:
            return redirect("formularios_inspecciones:pauta", id_ot=id_ot, id_equipo=id_equipo)
        messages.error(request, "Selecciona una OT y un equipo.")

    return render(request, "formularios_inspecciones/seleccionar.html", {
        "ordenes": ordenes,
        "equipos": [(e, e.id_equipo in con_pauta) for e in equipos],
    })


def _armar_pauta(equipo, eventos, valores_post=None, errores=None):
    """Arma la estructura de filas (una por viñeta) con los rowspan del formato PDF."""
    valores_post = valores_post or {}
    errores = errores or {}
    componentes = (
        equipo.componentes.order_by("id_componente")
        .prefetch_related("caracteristicas__limites")
    )

    secciones = []
    numero = 0
    total_limites = 0
    total_marcados = 0

    for comp in componentes:
        caracteristicas = [
            (car, list(car.limites.all()))
            for car in comp.caracteristicas.order_by("id_caracteristica")
        ]
        caracteristicas = [(c, ls) for c, ls in caracteristicas if ls]
        if not caracteristicas:
            continue  # p. ej. Polines: no es checklist

        numero += 1
        filas_comp = []
        for car, limites in caracteristicas:
            filas_car = []
            for lim in limites:
                ev = eventos.get(lim.id_limite)
                if lim.id_limite in valores_post:
                    v = valores_post[lim.id_limite]
                else:
                    v = {
                        "cumple": ev.cumple if ev else "",
                        "observacion": (ev.observacion or "") if ev else "",
                        "aviso": (ev.num_aviso or "") if ev else "",
                    }
                filas_car.append({
                    "limite": lim,
                    "evento": ev,
                    "valor": v,
                    "errores": errores.get(lim.id_limite, []),
                })
            res = resultado_caracteristica([f["valor"]["cumple"] for f in filas_car], len(filas_car))
            filas_car[0].update(primera_car=True, caracteristica=car,
                                rowspan_car=len(filas_car), resultado=res)
            total_limites += len(filas_car)
            total_marcados += sum(1 for f in filas_car if f["valor"]["cumple"])
            filas_comp.extend(filas_car)

        filas_comp[0].update(primera_comp=True, componente=comp,
                             numero=numero, rowspan_comp=len(filas_comp))

        titulo = (comp.clasificacion or "").strip().upper() or SECCION_POR_DEFECTO
        if not secciones or secciones[-1]["titulo"] != titulo:
            secciones.append({"titulo": titulo, "filas": []})
        secciones[-1]["filas"].extend(filas_comp)

    return secciones, total_limites, total_marcados


@login_required
def pauta_inspeccion(request, id_ot, id_equipo):
    ot = get_object_or_404(OrdenSap.objects.select_related("tipo_ot__pauta"), pk=id_ot)
    equipo = get_object_or_404(Equipo.objects.select_related("area"), pk=id_equipo)

    limites = list(
        LimitePermisible.objects.filter(caracteristica__componente__equipo=equipo)
    )
    eventos = {
        e.limite_id: e
        for e in EventoInspeccion.objects.filter(ot=ot, limite__in=limites)
    }

    if request.method == "POST":
        validador_imagen = forms.ImageField(required=False)
        valores_post, errores, a_guardar = {}, {}, []

        for lim in limites:
            i = lim.id_limite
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
                a_guardar.append((lim, cumple, obs, aviso, imagen, borrar))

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
            for lim, cumple, obs, aviso, imagen, borrar in a_guardar:
                ev = eventos.get(lim.id_limite) or EventoInspeccion(ot=ot, limite=lim)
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
    })
