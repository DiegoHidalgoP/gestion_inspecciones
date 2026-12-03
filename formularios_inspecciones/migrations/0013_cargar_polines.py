"""Datos base del registro de polines.

- En cada equipo que tiene el componente "Polines" crea el subcomponente "Polines"
  y la característica "Polines con observación".
- Crea el tipo de pauta "INSPECCIÓN DE POLINES" (sin .pptx) y lo asigna a las
  clasificaciones de OT de polines que no tienen pauta ("... INSPECCION ADI MEC POLINES ...").
"""
from django.db import migrations

COMPONENTE = "Polines"
CARACTERISTICA = "Polines con observación"
PAUTA = "INSPECCIÓN DE POLINES"


def cargar(apps, schema_editor):
    Componente = apps.get_model("formularios_inspecciones", "Componente")
    Subcomponente = apps.get_model("formularios_inspecciones", "Subcomponente")
    Caracteristica = apps.get_model("formularios_inspecciones", "CaracteristicaSubcomponente")
    TipoPauta = apps.get_model("formularios_inspecciones", "TipoPauta")
    ClasificacionOT = apps.get_model("data_sap", "ClasificacionOT")

    for comp in Componente.objects.filter(nombre__iexact=COMPONENTE):
        sub, _ = Subcomponente.objects.get_or_create(componente=comp, nombre=COMPONENTE)
        Caracteristica.objects.get_or_create(subcomponente=sub, descripcion=CARACTERISTICA,
                                             defaults={"orden": 1})

    pauta, _ = TipoPauta.objects.get_or_create(descripcion=PAUTA)
    ClasificacionOT.objects.filter(descripcion__icontains="POLINES", pauta__isnull=True).update(pauta=pauta)


def quitar(apps, schema_editor):
    """Reversa: borra el registro de polines (polines, sus temperaturas y los eventos
    de la característica) y los datos base que creó esta migración."""
    TipoPauta = apps.get_model("formularios_inspecciones", "TipoPauta")
    ClasificacionOT = apps.get_model("data_sap", "ClasificacionOT")
    Caracteristica = apps.get_model("formularios_inspecciones", "CaracteristicaSubcomponente")
    Subcomponente = apps.get_model("formularios_inspecciones", "Subcomponente")

    ClasificacionOT.objects.filter(pauta__descripcion=PAUTA).update(pauta=None)
    TipoPauta.objects.filter(descripcion=PAUTA).delete()

    ids = list(Caracteristica.objects.filter(
        descripcion=CARACTERISTICA, subcomponente__componente__nombre__iexact=COMPONENTE,
    ).values_list("pk", flat=True))
    if ids:
        marcas = ", ".join(["%s"] * len(ids))
        with schema_editor.connection.cursor() as c:
            # Orden: hijos antes que padres (las FK son PROTECT)
            c.execute("DELETE FROM temperatura_polines WHERE id_polin IN "
                      f"(SELECT id_polin FROM polines_registrados WHERE id_caracteristica IN ({marcas}))", ids)
            c.execute(f"DELETE FROM polines_registrados WHERE id_caracteristica IN ({marcas})", ids)
            for tabla in ("temperatura_polines", "evento_temperatura_poleas", "evento_imagen"):
                c.execute(f"DELETE FROM {tabla} WHERE id_inspeccion IN "
                          f"(SELECT id_inspeccion FROM evento_inspeccion WHERE id_caracteristica IN ({marcas}))", ids)
            c.execute(f"DELETE FROM evento_inspeccion WHERE id_caracteristica IN ({marcas})", ids)
            c.execute(f"DELETE FROM caracteristicas_subcomponente WHERE id_caracteristica IN ({marcas})", ids)
    Subcomponente.objects.filter(nombre=COMPONENTE, componente__nombre__iexact=COMPONENTE,
                                 caracteristicas__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0012_polines"),
        ("data_sap", "0007_equipos_faltantes_y_equipo_obligatorio"),
    ]

    operations = [
        migrations.RunPython(cargar, quitar),
    ]
