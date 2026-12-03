"""Quita ClasificacionOT y OrdenSap del estado de esta app (ahora viven en data_sap).

No modifica la base de datos: las tablas siguen intactas.
"""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0006_equipo_a_nombre_equipo"),
        ("data_sap", "0001_initial"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name="eventoinspeccion",
                    name="ot",
                    field=models.ForeignKey(
                        db_column="id_ot",
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="eventos",
                        to="data_sap.ordensap",
                    ),
                ),
                migrations.DeleteModel(name="OrdenSap"),
                migrations.DeleteModel(name="ClasificacionOT"),
            ],
            database_operations=[],
        ),
    ]
