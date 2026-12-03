from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.shortcuts import redirect, render

from .comparador import analizar_texto
from .models import ClasificacionOT, OrdenSap


def _asignaciones(post):
    """Clasificaciones elegidas a mano en la vista previa: campos tipo_<n° línea>."""
    resultado = {}
    for clave, valor in post.items():
        if clave.startswith("tipo_") and valor.isdigit():
            linea = clave.removeprefix("tipo_")
            if linea.isdigit():
                resultado[int(linea)] = int(valor)
    return resultado


def _analizar(texto, asignaciones=None):
    clasificaciones = list(ClasificacionOT.objects.select_related("equipo").order_by("descripcion"))
    numeros = [p.split()[1] for p in texto.splitlines() if len(p.split()) > 1]
    existentes = {o.numero_sap: o for o in OrdenSap.objects.filter(numero_sap__in=numeros)}
    return analizar_texto(texto, clasificaciones, existentes, asignaciones), clasificaciones


@login_required
@permission_required("data_sap.add_ordensap", raise_exception=True)
def cargar_ordenes(request):
    """Ingreso de OT pegando líneas 'fecha  N° SAP  descripción' copiadas desde SAP."""
    texto = request.POST.get("texto", "")
    filas, clasificaciones = [], []

    if request.method == "POST":
        filas, clasificaciones = _analizar(texto, _asignaciones(request.POST))
        if not filas:
            messages.error(request, "Pega al menos una línea.")

        elif request.POST.get("accion") == "guardar":
            listas = [f for f in filas if f.estado == "ok"]
            with transaction.atomic():
                # Se revisa de nuevo dentro de la transacción por si otra persona
                # registró el mismo número mientras se revisaba la vista previa.
                ya = set(OrdenSap.objects.select_for_update()
                         .filter(numero_sap__in=[f.numero_sap for f in listas])
                         .values_list("numero_sap", flat=True))
                nuevas = [OrdenSap(id_tipo_ot=f.clasificacion, numero_sap=f.numero_sap,
                                   descripcion=f.descripcion, fecha=f.fecha)
                          for f in listas if f.numero_sap not in ya]
                OrdenSap.objects.bulk_create(nuevas)

            if nuevas:
                messages.success(request, f"Se registraron {len(nuevas)} órdenes de trabajo.")
            omitidas = [f for f in filas if f.estado != "ok" or f.numero_sap in ya]
            if omitidas:
                detalle = ", ".join(f"línea {f.linea}" for f in omitidas)
                messages.error(request, f"{len(omitidas)} líneas no se guardaron ({detalle}). "
                                        "Revísalas y vuelve a cargarlas.")
            return redirect("data_sap:cargar_ordenes")

    resumen = {e: sum(1 for f in filas if f.estado == e)
               for e in ("ok", "sin_clasificacion", "existe", "error")}
    return render(request, "data_sap/cargar_ordenes.html", {
        "texto": texto,
        "filas": filas,
        "clasificaciones": clasificaciones,
        "resumen": resumen,
    })
