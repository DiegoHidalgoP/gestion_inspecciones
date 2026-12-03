from django.contrib import admin

from . import models

for m in [models.Area, models.Equipo, models.Correa, models.ApronFeeder,
          models.Componente, models.Subcomponente,
          models.CaracteristicaSubcomponente, models.TipoPauta]:
    admin.site.register(m)


class EventoTemperaturaPoleaInline(admin.TabularInline):
    model = models.EventoTemperaturaPolea
    extra = 0


class EventoImagenInline(admin.TabularInline):
    model = models.EventoImagen
    extra = 0
    fields = ["imagen"]  # la característica se copia sola desde el evento


@admin.register(models.EventoImagen)
class EventoImagenAdmin(admin.ModelAdmin):
    list_display = ["id_evento_imagen", "evento", "caracteristica", "imagen"]
    readonly_fields = ["caracteristica"]
    search_fields = ["evento__ot__numero_sap", "imagen"]
    list_select_related = ["evento__ot", "evento__caracteristica__subcomponente__componente__equipo",
                           "caracteristica__subcomponente__componente__equipo"]


class TemperaturaPolinInline(admin.TabularInline):
    model = models.TemperaturaPolin
    extra = 0
    raw_id_fields = ["evento"]


class CondicionPolinInline(admin.TabularInline):
    model = models.CondicionPolin
    extra = 0
    raw_id_fields = ["evento"]


class PolinDelAvisoInline(admin.TabularInline):
    model = models.PolinRegistrado
    extra = 0
    fields = ["mesa", "estacion", "posicion", "observacion"]
    readonly_fields = fields
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(models.AvisoRegistrado)
class AvisoRegistradoAdmin(admin.ModelAdmin):
    list_display = ["num_aviso", "descripcion", "caracteristica", "ot"]
    search_fields = ["num_aviso", "descripcion", "ot__numero_sap"]
    list_select_related = ["ot", "caracteristica__subcomponente__componente__equipo"]
    raw_id_fields = ["ot"]
    inlines = [PolinDelAvisoInline]


@admin.register(models.PolinRegistrado)
class PolinRegistradoAdmin(admin.ModelAdmin):
    list_display = ["id_polin", "equipo", "mesa", "estacion", "posicion", "aviso", "observacion",
                    "fecha_inicio", "fecha_actualizacion"]
    list_filter = ["caracteristica__subcomponente__componente__equipo", "mesa"]
    search_fields = ["posicion", "observacion", "condiciones__condicion", "aviso__num_aviso"]
    raw_id_fields = ["aviso"]
    list_select_related = ["caracteristica__subcomponente__componente__equipo", "aviso"]
    inlines = [CondicionPolinInline, TemperaturaPolinInline]

    @admin.display(description="equipo", ordering="caracteristica__subcomponente__componente__equipo")
    def equipo(self, obj):
        return obj.caracteristica.subcomponente.componente.equipo.nombre


@admin.register(models.TemperaturaPolin)
class TemperaturaPolinAdmin(admin.ModelAdmin):
    list_display = ["id_evento_temperatura_polin", "polin", "evento", "temperatura"]
    search_fields = ["evento__ot__numero_sap", "polin__posicion"]
    list_select_related = ["polin", "evento__ot", "evento__caracteristica__subcomponente__componente__equipo"]
    raw_id_fields = ["evento"]


@admin.register(models.CondicionPolin)
class CondicionPolinAdmin(admin.ModelAdmin):
    list_display = ["id_evento_condicion_polin", "polin", "evento", "condicion"]
    search_fields = ["evento__ot__numero_sap", "polin__posicion", "condicion"]
    list_select_related = ["polin", "evento__ot", "evento__caracteristica__subcomponente__componente__equipo"]
    raw_id_fields = ["evento"]


@admin.register(models.UbicacionTemperaturaPolea)
class UbicacionTemperaturaPoleaAdmin(admin.ModelAdmin):
    list_display = ["id_ubicacion_temperatura_poleas", "caracteristica", "lado"]
    list_select_related = ["caracteristica__subcomponente__componente__equipo"]


@admin.register(models.EventoTemperaturaPolea)
class EventoTemperaturaPoleaAdmin(admin.ModelAdmin):
    list_display = ["id_temperatura_poleas", "evento", "ubicacion", "valor_registrado"]
    list_filter = ["ubicacion__lado", "evento__ot"]
    search_fields = ["evento__ot__numero_sap"]
    list_select_related = ["evento__ot", "evento__caracteristica__subcomponente__componente__equipo",
                           "ubicacion__caracteristica__subcomponente__componente__equipo"]


@admin.register(models.EventoInspeccion)
class EventoInspeccionAdmin(admin.ModelAdmin):
    inlines = [EventoTemperaturaPoleaInline, EventoImagenInline]
    # fecha_registro usa auto_now_add, por lo que Django la excluye del formulario.
    # Declararla como solo lectura permite verla (sin poder modificarla).
    readonly_fields = ["fecha_registro"]
    list_display = ["id_inspeccion", "ot", "caracteristica", "cumple", "num_aviso",
                    "usuario", "fecha_registro"]
    list_filter = ["cumple", "ot", "fecha_registro"]
    search_fields = ["ot__numero_sap", "num_aviso", "observacion",
                     "caracteristica__descripcion", "caracteristica__subcomponente__nombre"]
    list_select_related = ["ot", "usuario", "caracteristica__subcomponente__componente__equipo"]
