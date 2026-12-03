import logging
import subprocess

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect

from data_sap.models import OrdenSap
from formularios_inspecciones.models import Equipo

from .generador import ErrorPlantilla, a_pdf, llenar_pauta

log = logging.getLogger(__name__)

TIPOS = {
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "pdf": "application/pdf",
}


@login_required
def descargar_pauta(request, id_ot, id_equipo, formato):
    """Descarga la pauta SOMA llenada con los eventos guardados de la OT (pptx o pdf)."""
    ot = get_object_or_404(OrdenSap.objects.select_related("id_tipo_ot__pauta"), pk=id_ot)
    equipo = get_object_or_404(Equipo, pk=id_equipo)
    volver = redirect("formularios_inspecciones:pauta", id_ot=id_ot, id_equipo=id_equipo)

    try:
        resultado = llenar_pauta(ot, equipo)
        contenido = resultado.contenido
        nombre = f"PAUTA_SOMA_OT_{ot.numero_sap}"
        if formato == "pdf":
            contenido = a_pdf(contenido, nombre)
    except ErrorPlantilla as e:
        messages.error(request, f"No se pudo generar la pauta: {e}")
        return volver
    except (subprocess.SubprocessError, OSError):
        log.exception("Falló la conversión a PDF de la OT %s", ot.numero_sap)
        messages.error(request, "No se pudo convertir la pauta a PDF. Descarga el PPTX e inténtalo de nuevo.")
        return volver

    for aviso in resultado.advertencias:
        log.warning("OT %s: %s", ot.numero_sap, aviso)

    respuesta = HttpResponse(contenido, content_type=TIPOS[formato])
    respuesta["Content-Disposition"] = f'attachment; filename="{nombre}.{formato}"'
    return respuesta
