from django.contrib import admin

from .models import ClasificacionOT, OrdenSap


@admin.register(ClasificacionOT)
class ClasificacionOTAdmin(admin.ModelAdmin):
    list_display = ["id_tipo_ot", "descripcion", "equipo", "inspectores", "tag",
                    "ubicacion_tecnica", "pauta", "estatus", "personas", "hh"]
    list_filter = ["inspectores", "pauta", "equipo"]
    search_fields = ["descripcion", "tag", "ubicacion_tecnica",
                     "equipo__nombre", "equipo__tag"]
    list_select_related = ["equipo", "pauta"]


@admin.register(OrdenSap)
class OrdenSapAdmin(admin.ModelAdmin):
    list_display = ["numero_sap", "fecha", "descripcion", "id_tipo_ot"]
    list_filter = ["id_tipo_ot__inspectores"]
    search_fields = ["numero_sap", "descripcion", "id_tipo_ot__descripcion"]
    list_select_related = ["id_tipo_ot"]
