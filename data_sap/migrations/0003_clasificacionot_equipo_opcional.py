from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    """id_equipo pasa a ser opcional: hay OT (aprons, picarrocas, topografía)
    sin equipo en la tabla equipos."""

    dependencies = [
        ("data_sap", "0002_clasificacionot_nuevo_esquema"),
    ]

    operations = [
        migrations.AlterField(
            model_name="clasificacionot",
            name="equipo",
            field=models.ForeignKey(
                blank=True, null=True, db_column="id_equipo",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clasificaciones_ot",
                to="formularios_inspecciones.equipo",
            ),
        ),
    ]
