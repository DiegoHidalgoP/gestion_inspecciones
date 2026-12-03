"""polines_registrados.observacion pasa a ser opcional (NULL).

Reversa: las observaciones vacías (NULL) quedan como "" antes de volver a NOT NULL.
"""
from django.db import migrations, models


def nulos_a_vacio(apps, schema_editor):
    Polin = apps.get_model("formularios_inspecciones", "PolinRegistrado")
    Polin.objects.filter(observacion__isnull=True).update(observacion="")


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0016_varias_condiciones_polin"),
    ]

    operations = [
        migrations.AlterField(
            model_name="polinregistrado",
            name="observacion",
            field=models.TextField(blank=True, null=True, verbose_name="observación"),
        ),
        # Solo actúa al revertir (se ejecuta antes de volver la columna a NOT NULL)
        migrations.RunPython(migrations.RunPython.noop, nulos_a_vacio),
    ]
