import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


def asignar_pautas(apps, schema_editor):
    """Crea un tipo de pauta a partir de la descripción de cada clasificación existente.

    'Inspección mecánica correas transportadoras - Principal 01'
        -> tipo de pauta 'Inspección mecánica correas transportadoras'
    """
    TipoPauta = apps.get_model("formularios_inspecciones", "TipoPauta")
    ClasificacionOT = apps.get_model("formularios_inspecciones", "ClasificacionOT")
    for c in ClasificacionOT.objects.all():
        nombre = c.descripcion.split(" - ")[0].strip() or c.descripcion
        pauta = TipoPauta.objects.filter(descripcion=nombre).first() or \
            TipoPauta.objects.create(descripcion=nombre)
        c.pauta_id = pauta.id_pauta
        if not c.equipo:
            c.equipo = c.nombre_equipo
        c.save(update_fields=["pauta", "equipo"])


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0002_clasificacionot_area_tag_nombre_equipo_estatus"),
    ]

    operations = [
        migrations.CreateModel(
            name="TipoPauta",
            fields=[
                ("id_pauta", models.AutoField(primary_key=True, serialize=False)),
                ("descripcion", models.CharField(max_length=200)),
                ("archivo", models.FileField(
                    blank=True,
                    help_text="Archivo .pptx base de la pauta",
                    upload_to="pautas/",
                    validators=[django.core.validators.FileExtensionValidator(["pptx"])],
                )),
            ],
            options={"db_table": "tipos_pauta"},
        ),
        migrations.AddField(
            model_name="clasificacionot",
            name="equipo",
            field=models.CharField(default="", max_length=150),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="clasificacionot",
            name="pauta",
            field=models.ForeignKey(
                db_column="id_pauta", null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clasificaciones",
                to="formularios_inspecciones.tipopauta",
            ),
        ),
        migrations.RunPython(asignar_pautas, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="clasificacionot",
            name="pauta",
            field=models.ForeignKey(
                db_column="id_pauta",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clasificaciones",
                to="formularios_inspecciones.tipopauta",
            ),
        ),
        migrations.RemoveField(
            model_name="clasificacionot",
            name="descripcion",
        ),
    ]
