"""Varias imágenes por evento de inspección (tabla evento_imagen).

Crea evento_imagen, copia la imagen que tuviera cada evento a la tabla nueva
(el archivo no se mueve) y quita la columna evento_inspeccion.imagen.
"""
import django.db.models.deletion
from django.db import migrations, models

import formularios_inspecciones.models


def traspasar_imagenes(apps, schema_editor):
    EventoInspeccion = apps.get_model("formularios_inspecciones", "EventoInspeccion")
    EventoImagen = apps.get_model("formularios_inspecciones", "EventoImagen")
    for ev in EventoInspeccion.objects.exclude(imagen="").exclude(imagen__isnull=True):
        EventoImagen.objects.create(evento_id=ev.pk, caracteristica_id=ev.caracteristica_id,
                                    imagen=ev.imagen.name)


def devolver_imagenes(apps, schema_editor):
    """Reversa: vuelve la primera imagen de cada evento a la columna antigua."""
    EventoInspeccion = apps.get_model("formularios_inspecciones", "EventoInspeccion")
    EventoImagen = apps.get_model("formularios_inspecciones", "EventoImagen")
    for img in EventoImagen.objects.exclude(imagen="").exclude(imagen__isnull=True).order_by("-pk"):
        EventoInspeccion.objects.filter(pk=img.evento_id).update(imagen=img.imagen.name)


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0010_cargar_ubicaciones_temperatura"),
    ]

    operations = [
        migrations.CreateModel(
            name="EventoImagen",
            fields=[
                ("id_evento_imagen", models.AutoField(primary_key=True, serialize=False)),
                ("imagen", models.ImageField(
                    blank=True, max_length=255, null=True,
                    upload_to=formularios_inspecciones.models.ruta_imagen_inspeccion)),
                ("caracteristica", models.ForeignKey(
                    db_column="id_caracteristica_subcomponente",
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="imagenes",
                    to="formularios_inspecciones.caracteristicasubcomponente")),
                ("evento", models.ForeignKey(
                    db_column="id_inspeccion",
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="imagenes",
                    to="formularios_inspecciones.eventoinspeccion")),
            ],
            options={
                "verbose_name": "imagen de inspección",
                "verbose_name_plural": "imágenes de inspección",
                "db_table": "evento_imagen",
                "ordering": ["evento", "id_evento_imagen"],
            },
        ),
        migrations.RunPython(traspasar_imagenes, devolver_imagenes),
        migrations.RemoveField(
            model_name="eventoinspeccion",
            name="imagen",
        ),
    ]
