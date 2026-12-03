"""Agrega polines_registrados.condicion (texto libre, obligatoria).

Los polines ya registrados quedan con condición vacía; el formulario pide completarla
la próxima vez que se guarde la OT.
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0013_cargar_polines"),
    ]

    operations = [
        migrations.AddField(
            model_name="polinregistrado",
            name="condicion",
            field=models.CharField(default="", help_text="Condición del polín, en texto libre",
                                   max_length=120, verbose_name="condición"),
            preserve_default=False,
        ),
    ]
