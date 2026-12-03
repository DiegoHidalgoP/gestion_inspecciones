"""Vuelve a agregar ordenes_sap.descripcion (texto breve de la OT en SAP), según el diagrama ER.

Las OT ya registradas perdieron su texto al quitar el campo en 0004; se rellenan con la
descripción de su clasificación, que es el texto con el que se clasificaron al cargarlas.
"""
from django.db import migrations, models


def rellenar_descripcion(apps, schema_editor):
    OrdenSap = apps.get_model("data_sap", "OrdenSap")
    for ot in OrdenSap.objects.select_related("id_tipo_ot").filter(descripcion=""):
        ot.descripcion = ot.id_tipo_ot.descripcion
        ot.save(update_fields=["descripcion"])


class Migration(migrations.Migration):

    dependencies = [
        ("data_sap", "0005_rename_tipo_ot_ordensap_id_tipo_ot"),
    ]

    operations = [
        migrations.AddField(
            model_name="ordensap",
            name="descripcion",
            field=models.CharField(default="", max_length=200),
            preserve_default=False,
        ),
        migrations.RunPython(rellenar_descripcion, migrations.RunPython.noop),
    ]
