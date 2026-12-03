from datetime import date

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from data_sap.models import OrdenSap

from . import polines as reg_polines
from .models import (PAUTA_POLINES, CaracteristicaSubcomponente, Equipo, EventoImagen,
                     EventoInspeccion, EventoTemperaturaPolea)

CUMPLE_VALIDOS = {c.value for c in EventoInspeccion.Cumple}
SECCION_POR_DEFECTO = "ACTIVIDADES DE INSPECCIÓN"

# Este formulario solo trabaja con OT cuya clasificación usa esta pauta
# (tipos_pauta.id_pauta = 2: CP01 principal inferior).
PAUTA_FORMULARIO = 2


def ordenes_del_formulario():
    """OT de la pauta CP01 y OT de inspección de polines."""
    return (OrdenSap.objects
            .filter(Q(id_tipo_ot__pauta_id=PAUTA_FORMULARIO)
                    | Q(id_tipo_ot__pauta__descripcion=PAUTA_POLINES))
            .select_related("id_tipo_ot__pauta", "id_tipo_ot__equipo"))


def es_ot_polines(ot):
    return ot.id_tipo_ot.pauta is not None and ot.id_tipo_ot.pauta.descripcion == PAUTA_POLINES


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
        elegida = base.filter(pk=id_ot).first() if id_ot.isdigit() else None
        if elegida is not None and es_ot_polines(elegida):
            return redirect("formularios_inspecciones:polines", id_ot=elegida.id_ot)
        if not (id_ot.isdigit() and id_equipo.isdigit()):
            messages.error(request, "Selecciona una OT y un equipo.")
        elif elegida is None:
            messages.error(request, "La OT elegida no corresponde a esta pauta.")
        else:
            return redirect("formularios_inspecciones:pauta", id_ot=id_ot, id_equipo=id_equipo)

    return render(request, "formularios_inspecciones/seleccionar.html", {
        "fechas": fechas,
        "fecha": fecha,
        "ordenes": [(o, es_ot_polines(o)) for o in ordenes],
        "equipos": [(e, e.id_equipo in con_pauta) for e in equipos],
    })


MAX_IMAGENES = 5            # por punto de inspección
MAX_MB_IMAGEN = 10          # por archivo
TEMPERATURA_MIN, TEMPERATURA_MAX = -40, 250  # °C aceptados en el formulario
TEMPERATURA_NORMAL = 70  # °C, condición normal de operación del pillow block


def _texto_temperatura(valor):
    return f"{valor:g}".replace(".", ",") if valor is not None else ""


def _leer_temperatura(texto):
    """'65,5' -> 65.5; None si no es un número."""
    try:
        return float(texto.replace(",", "."))
    except ValueError:
        return None


def _armar_pauta(equipo, eventos, valores_post=None, errores=None):
    """Arma la estructura de filas (una por viñeta) con los rowspan del formato PDF."""
    valores_post = valores_post or {}
    errores = errores or {}
    componentes = (
        equipo.componentes.order_by("id_componente")
        .prefetch_related("subcomponentes__caracteristicas__ubicaciones_temperatura")
    )

    secciones = []
    numero = 0
    total_caracteristicas = 0
    total_marcados = 0

    for comp in componentes:
        if comp.es_polines:
            continue  # va en su propia sección (registro de polines)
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
                        "temps": {
                            t.ubicacion_id: _texto_temperatura(t.valor_registrado)
                            for t in ev.temperaturas.all()
                        } if ev else {},
                    }
                temps = []
                for u in car.ubicaciones_temperatura.all():
                    texto = v["temps"].get(u.id_ubicacion_temperatura_poleas, "")
                    medida = _leer_temperatura(texto) if texto else None
                    temps.append({"ubicacion": u, "valor": texto,
                                  "alta": medida is not None and medida > TEMPERATURA_NORMAL})
                filas_sub.append({
                    "caracteristica": car,
                    "temps": temps,
                    "imagenes": [
                        {"img": img, "quitar": img.pk in v.get("borrar", ())}
                        for img in (ev.imagenes.all() if ev else [])
                    ],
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

    car_polines = reg_polines.caracteristica_polines(equipo)
    caracteristicas = list(
        CaracteristicaSubcomponente.objects.filter(subcomponente__componente__equipo=equipo)
        .exclude(pk=car_polines.pk if car_polines else None)
        .prefetch_related("ubicaciones_temperatura")
    )
    eventos = {
        e.caracteristica_id: e
        for e in EventoInspeccion.objects.filter(ot=ot, caracteristica__in=caracteristicas)
        .prefetch_related("temperaturas", "imagenes")
    }

    if request.method == "POST":
        validador_imagen = forms.ImageField(required=False)
        valores_post, errores, a_guardar = {}, {}, []

        for car in caracteristicas:
            i = car.id_caracteristica
            cumple = request.POST.get(f"cumple_{i}", "")
            obs = request.POST.get(f"obs_{i}", "").strip()
            aviso = request.POST.get(f"aviso_{i}", "").strip()
            imagenes = request.FILES.getlist(f"img_{i}")
            ev_actual = eventos.get(i)
            ids_actuales = {img.pk for img in ev_actual.imagenes.all()} if ev_actual else set()
            borrar = {int(x) for x in request.POST.getlist(f"borrar_img_{i}")
                      if x.isdigit() and int(x) in ids_actuales}
            ubicaciones = list(car.ubicaciones_temperatura.all())
            textos_temp = {
                u.id_ubicacion_temperatura_poleas:
                    request.POST.get(f"temp_{i}_{u.id_ubicacion_temperatura_poleas}", "").strip()
                for u in ubicaciones
            }
            valores_post[i] = {"cumple": cumple, "observacion": obs, "aviso": aviso,
                               "temps": textos_temp, "borrar": borrar}

            err = []
            temps = {}
            for u in ubicaciones:
                texto = textos_temp[u.id_ubicacion_temperatura_poleas]
                if not texto:
                    continue
                valor = _leer_temperatura(texto)
                if valor is None or not TEMPERATURA_MIN <= valor <= TEMPERATURA_MAX:
                    err.append(f"Temperatura {u.sigla}: ingresa un número entre "
                               f"{TEMPERATURA_MIN} y {TEMPERATURA_MAX} °C.")
                else:
                    temps[u] = valor
            if ubicaciones and cumple in ("SI", "NO") and len(temps) < len(ubicaciones):
                faltan = ", ".join(u.sigla for u in ubicaciones if u not in temps)
                if not any(e.startswith("Temperatura") for e in err):
                    err.append(f"Registra la temperatura medida ({faltan}).")
            if cumple and cumple not in CUMPLE_VALIDOS:
                err.append("Valor de 'cumple' no válido.")
            if not cumple and (obs or aviso or imagenes or any(textos_temp.values())):
                err.append("Marca SI, NO o N/A antes de agregar observación, aviso, "
                           "temperatura o imagen.")
            if cumple == "NO" and not obs:
                err.append("Si no cumple, describe el hallazgo en la observación.")
            if aviso and not (aviso.isdigit() and len(aviso) <= 12):
                err.append("El N° de aviso debe tener solo dígitos (máx. 12).")
            validas = []
            for archivo in imagenes:
                if archivo.size > MAX_MB_IMAGEN * 1024 * 1024:
                    err.append(f"«{archivo.name}» pesa más de {MAX_MB_IMAGEN} MB.")
                    continue
                try:
                    validas.append(validador_imagen.clean(archivo))
                except ValidationError:
                    err.append(f"«{archivo.name}» no es una imagen válida.")
            if len(ids_actuales) - len(borrar) + len(imagenes) > MAX_IMAGENES:
                err.append(f"Máximo {MAX_IMAGENES} imágenes por punto "
                           f"(ya hay {len(ids_actuales) - len(borrar)}).")
            if err:
                errores[i] = err
            elif cumple:
                # N/A: no se midió, se descartan las temperaturas
                a_guardar.append((car, cumple, obs, aviso, validas, borrar,
                                  {} if cumple == "NA" else temps))

        polines = reg_polines.armar(car_polines, ot, request.POST) if car_polines else None
        n_errores = len(errores) + (polines.errores if polines else 0)
        if n_errores:
            messages.error(
                request,
                f"No se guardó nada: hay {n_errores} punto(s) con errores (marcados en rojo). "
                "Si habías adjuntado imágenes, vuelve a seleccionarlas.",
            )
            secciones, total, marcados = _armar_pauta(equipo, eventos, valores_post, errores)
            return render(request, "formularios_inspecciones/pauta.html", {
                "ot": ot, "equipo": equipo, "secciones": secciones,
                "total": total, "marcados": marcados, "polines": polines,
            }, status=400)

        with transaction.atomic():
            for car, cumple, obs, aviso, imagenes, borrar, temps in a_guardar:
                ev = eventos.get(car.id_caracteristica) or EventoInspeccion(ot=ot, caracteristica=car)
                ev.cumple = cumple
                ev.observacion = obs or None
                ev.num_aviso = aviso or None
                ev.usuario = request.user
                ev.save()
                # El archivo se borra del disco con la señal post_delete de EventoImagen
                ev.imagenes.filter(pk__in=borrar).delete()
                for archivo in imagenes:
                    EventoImagen.objects.create(evento=ev, imagen=archivo)
                if car.ubicaciones_temperatura.all():
                    ev.temperaturas.exclude(ubicacion__in=list(temps)).delete()
                    for u, valor in temps.items():
                        EventoTemperaturaPolea.objects.update_or_create(
                            evento=ev, ubicacion=u, defaults={"valor_registrado": valor})
            n_polines = reg_polines.guardar(polines, request.user) if polines else 0

        texto = f"Inspección guardada: {len(a_guardar)} punto(s) registrados"
        if n_polines:
            texto += f" y {n_polines} polín(es) actualizados"
        messages.success(request, texto + ".")
        return redirect(reverse("formularios_inspecciones:pauta", args=[ot.id_ot, equipo.id_equipo]))

    secciones, total, marcados = _armar_pauta(equipo, eventos)
    return render(request, "formularios_inspecciones/pauta.html", {
        "ot": ot, "equipo": equipo, "secciones": secciones,
        "total": total, "marcados": marcados,
        "hay_eventos": bool(eventos),
        "polines": reg_polines.armar(car_polines, ot) if car_polines else None,
    })


@login_required
def polines_inspeccion(request, id_ot):
    """Formulario de las OT de inspección de polines: registro de polines con observación."""
    ot = get_object_or_404(OrdenSap.objects.select_related("id_tipo_ot__pauta", "id_tipo_ot__equipo__area"),
                           pk=id_ot)
    if not es_ot_polines(ot):
        messages.error(request, f"La OT {ot.numero_sap} no es una inspección de polines.")
        return redirect("formularios_inspecciones:seleccionar")
    equipo = ot.id_tipo_ot.equipo
    car = reg_polines.caracteristica_polines(equipo)
    if car is None:
        messages.error(request, f"El equipo {equipo.nombre} no tiene cargado el componente "
                                "«Polines» con la característica «Polines con observación».")
        return redirect("formularios_inspecciones:seleccionar")

    if request.method == "POST":
        polines = reg_polines.armar(car, ot, request.POST)
        if polines.errores:
            messages.error(request, f"No se guardó nada: hay {polines.errores} polín(es) con errores "
                                    "(marcados en rojo).")
            return render(request, "formularios_inspecciones/polines.html",
                          {"ot": ot, "equipo": equipo, "polines": polines}, status=400)
        with transaction.atomic():
            n = reg_polines.guardar(polines, request.user)
        if n:
            messages.success(request, f"Registro de polines guardado: {n} polín(es) actualizados.")
        else:
            messages.success(request, "No había cambios que guardar.")
        return redirect("formularios_inspecciones:polines", id_ot=ot.id_ot)

    return render(request, "formularios_inspecciones/polines.html",
                  {"ot": ot, "equipo": equipo, "polines": reg_polines.armar(car, ot)})
