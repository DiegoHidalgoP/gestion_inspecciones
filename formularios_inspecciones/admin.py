from django.contrib import admin

from . import models

for m in [models.Area, models.Equipo, models.Correa, models.ApronFeeder,
          models.Componente, models.CaracteristicaComponente,
          models.LimitePermisible, models.TipoPauta, models.ClasificacionOT,
          models.OrdenSap]:
    admin.site.register(m)


@admin.register(models.EventoInspeccion)
class EventoInspeccionAdmin(admin.ModelAdmin):
    # fecha_registro usa auto_now_add, por lo que Django la excluye del formulario.
    # Declararla como solo lectura permite verla (sin poder modificarla).
    readonly_fields = ["fecha_registro"]
    list_display = ["id_inspeccion", "ot", "limite", "cumple", "num_aviso",
                    "usuario", "fecha_registro"]
    list_filter = ["cumple", "ot", "fecha_registro"]
    search_fields = ["ot__numero_sap", "num_aviso", "observacion",
                     "limite__descripcion", "limite__caracteristica__nombre"]
    list_select_related = ["ot", "usuario", "limite__caracteristica__componente__equipo"]
