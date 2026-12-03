"""Traslada ClasificacionOT y OrdenSap desde formularios_inspecciones.

Solo cambia el *estado* de Django: las tablas `clasificacion_ot` y `ordenes_sap`
ya existen en MySQL y conservan su nombre, datos y llaves foráneas.
"""
import django.db.models.deletion
from django.db import migrations, models


def mover_content_types(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.filter(
        app_label="formularios_inspecciones", model__in=["clasificacionot", "ordensap"]
    ).update(app_label="data_sap")


def devolver_content_types(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    ContentType.objects.filter(
        app_label="data_sap", model__in=["clasificacionot", "ordensap"]
    ).update(app_label="formularios_inspecciones")


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("formularios_inspecciones", "0006_equipo_a_nombre_equipo"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="ClasificacionOT",
                    fields=[
                        ("id_tipo_ot", models.AutoField(primary_key=True, serialize=False)),
                        ("equipo_inspectores", models.CharField(max_length=100)),
                        ("ubicacion_tecnica", models.CharField(blank=True, max_length=40)),
                        ("tag", models.CharField(blank=True, max_length=50)),
                        ("nombre_equipo", models.CharField(max_length=150)),
                        ("estatus", models.CharField(blank=True, max_length=50)),
                        ("personas", models.IntegerField(blank=True, null=True)),
                        ("hh", models.IntegerField(blank=True, null=True)),
                        ("pauta", models.ForeignKey(
                            blank=True, null=True, db_column="id_pauta",
                            on_delete=django.db.models.deletion.PROTECT,
                            related_name="clasificaciones",
                            to="formularios_inspecciones.tipopauta",
                        )),
                    ],
                    options={"db_table": "clasificacion_ot"},
                ),
                migrations.CreateModel(
                    name="OrdenSap",
                    fields=[
                        ("id_ot", models.AutoField(primary_key=True, serialize=False)),
                        ("numero_sap", models.CharField(max_length=12, unique=True)),
                        ("descripcion", models.CharField(max_length=200)),
                        ("fecha", models.DateField()),
                        ("tipo_ot", models.ForeignKey(
                            db_column="id_tipo_ot",
                            on_delete=django.db.models.deletion.PROTECT,
                            related_name="ordenes",
                            to="data_sap.clasificacionot",
                        )),
                    ],
                    options={"db_table": "ordenes_sap", "ordering": ["-fecha"]},
                ),
            ],
            database_operations=[],
        ),
        migrations.RunPython(mover_content_types, devolver_content_types),
    ]
