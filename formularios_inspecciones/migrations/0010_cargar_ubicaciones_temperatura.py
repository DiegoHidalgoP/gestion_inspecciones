"""Carga las ubicaciones de temperatura de poleas (pillow block LD / LI).

Características 43, 61, 79 y 96: «Temperatura pillow block LD / LI» de las poleas
#1 a #4 de la correa Principal 1. Si una característica no existe (base nueva sin
la pauta cargada), su fila se omite.
"""
from django.db import migrations

# (id_ubicacion_temperatura_poleas, id_caracteristica_subcomponente, lado)
UBICACIONES = [
    (1, 43, "derecho"),
    (2, 43, "izquierdo"),
    (3, 61, "derecho"),
    (4, 61, "izquierdo"),
    (5, 79, "derecho"),
    (6, 79, "izquierdo"),
    (7, 96, "derecho"),
    (8, 96, "izquierdo"),
]


def cargar(apps, schema_editor):
    Caracteristica = apps.get_model("formularios_inspecciones", "CaracteristicaSubcomponente")
    Ubicacion = apps.get_model("formularios_inspecciones", "UbicacionTemperaturaPolea")
    existentes = set(Caracteristica.objects.filter(
        pk__in={c for _, c, _ in UBICACIONES}).values_list("pk", flat=True))
    for pk, id_car, lado in UBICACIONES:
        if id_car in existentes:
            Ubicacion.objects.update_or_create(
                pk=pk, defaults={"caracteristica_id": id_car, "lado": lado})


def quitar(apps, schema_editor):
    Ubicacion = apps.get_model("formularios_inspecciones", "UbicacionTemperaturaPolea")
    Ubicacion.objects.filter(pk__in=[pk for pk, _, _ in UBICACIONES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0009_temperatura_poleas"),
    ]

    operations = [
        migrations.RunPython(cargar, quitar),
    ]
