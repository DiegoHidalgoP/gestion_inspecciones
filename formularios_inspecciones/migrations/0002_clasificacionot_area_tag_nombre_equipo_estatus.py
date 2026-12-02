from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="clasificacionot",
            name="area",
            field=models.CharField(default="", max_length=100),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="clasificacionot",
            name="tag",
            field=models.CharField(default="", max_length=50),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="clasificacionot",
            name="nombre_equipo",
            field=models.CharField(default="", max_length=150),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="clasificacionot",
            name="estatus",
            field=models.CharField(default="", max_length=50),
            preserve_default=False,
        ),
    ]
