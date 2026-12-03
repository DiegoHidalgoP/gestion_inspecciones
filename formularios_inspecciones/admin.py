from django.contrib import admin

from . import models

for m in [models.Area, models.Equipo, models.Correa, models.ApronFeeder,
          models.Componente, models.Subcomponente,
          models.CaracteristicaSubcomponente, models.TipoPauta]:
    admin.site.register(m)


@admin.register(models.EventoInspeccion)
class EventoInspeccionAdmin(admin.ModelAdmin):
    # fecha_registro usa auto_now_add, por lo que Django la excluye del formulario.
    # Declararla como solo lectura permite verla (sin poder modificarla).
    readonly_fields = ["fecha_registro"]
    list_display = ["id_inspeccion", "ot", "caracteristica", "cumple", "num_aviso",
                    "usuario", "fecha_registro"]
    list_filter = ["cumple", "ot", "fecha_registro"]
    search_fields = ["ot__numero_sap", "num_aviso", "observacion",
                     "caracteristica__descripcion", "caracteristica__subcomponente__nombre"]
    list_select_related = ["ot", "usuario", "caracteristica__subcomponente__componente__equipo"]
