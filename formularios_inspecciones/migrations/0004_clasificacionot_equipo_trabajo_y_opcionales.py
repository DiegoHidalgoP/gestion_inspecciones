import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0003_tipos_pauta_y_clasificacion_ot"),
    ]

    operations = [
        migrations.RenameField(
            model_name="clasificacionot",
            old_name="area",
            new_name="equipo_trabajo",
        ),
        migrations.AlterField(
            model_name="clasificacionot",
            name="pauta",
            field=models.ForeignKey(
                blank=True, null=True, db_column="id_pauta",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clasificaciones",
                to="formularios_inspecciones.tipopauta",
            ),
        ),
        migrations.AlterField(
            model_name="clasificacionot", name="ubicacion_tecnica",
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AlterField(
            model_name="clasificacionot", name="tag",
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AlterField(
            model_name="clasificacionot", name="nombre_equipo",
            field=models.CharField(blank=True, max_length=150),
        ),
        migrations.AlterField(
            model_name="clasificacionot", name="estatus",
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AlterField(
            model_name="clasificacionot", name="personas",
            field=models.IntegerField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="clasificacionot", name="hh",
            field=models.IntegerField(blank=True, null=True),
        ),
    ]
