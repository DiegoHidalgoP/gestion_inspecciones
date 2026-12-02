from django.db import migrations, models


def copiar_equipo_a_nombre(apps, schema_editor):
    ClasificacionOT = apps.get_model("formularios_inspecciones", "ClasificacionOT")
    for c in ClasificacionOT.objects.all():
        if c.equipo and not c.nombre_equipo:
            c.nombre_equipo = c.equipo
            c.save(update_fields=["nombre_equipo"])


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0005_rename_equipo_trabajo_equipo_inspectores"),
    ]

    operations = [
        migrations.RunPython(copiar_equipo_a_nombre, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name="clasificacionot",
            name="equipo",
        ),
        migrations.AlterField(
            model_name="clasificacionot",
            name="nombre_equipo",
            field=models.CharField(max_length=150),
        ),
    ]
