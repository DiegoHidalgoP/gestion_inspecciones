from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0004_clasificacionot_equipo_trabajo_y_opcionales"),
    ]

    operations = [
        migrations.RenameField(
            model_name="clasificacionot",
            old_name="equipo_trabajo",
            new_name="equipo_inspectores",
        ),
    ]
