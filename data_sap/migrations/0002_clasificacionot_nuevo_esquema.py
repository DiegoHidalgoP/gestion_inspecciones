from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    """Nuevo esquema de clasificacion_ot.

    La tabla se vació antes de aplicar esta migración (respaldo en JSON),
    por eso los campos obligatorios nuevos no necesitan copiar datos.
    """

    dependencies = [
        ("data_sap", "0001_initial"),
        ("formularios_inspecciones", "0007_mover_ot_a_data_sap"),
    ]

    operations = [
        migrations.RenameField("clasificacionot", "equipo_inspectores", "inspectores"),
        migrations.RemoveField("clasificacionot", "nombre_equipo"),
        migrations.AddField(
            model_name="clasificacionot",
            name="descripcion",
            field=models.CharField(max_length=200, default=""),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="clasificacionot",
            name="equipo",
            field=models.ForeignKey(
                db_column="id_equipo", default=1,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clasificaciones_ot",
                to="formularios_inspecciones.equipo",
            ),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="clasificacionot",
            name="ubicacion_tecnica",
            field=models.CharField(max_length=40, null=True, blank=True),
        ),
        migrations.AlterField(
            model_name="clasificacionot",
            name="tag",
            field=models.CharField(max_length=50, null=True, blank=True),
        ),
        migrations.AlterField(
            model_name="clasificacionot",
            name="estatus",
            field=models.CharField(max_length=50, null=True, blank=True),
        ),
    ]
