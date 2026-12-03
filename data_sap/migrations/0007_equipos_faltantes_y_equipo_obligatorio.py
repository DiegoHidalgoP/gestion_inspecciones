"""clasificacion_ot.id_equipo pasa a ser obligatorio, según el diagrama ER.

Antes (0003) era opcional porque aprons, picarrocas y el buzón no estaban en `equipos`.
Esta migración crea esos equipos, asigna cada clasificación sin equipo según su
ubicación técnica y luego hace NOT NULL la columna.

Revisa EQUIPOS_NUEVOS y POR_UBICACION antes de aplicarla: tags TMP-0NN provisorios,
igual que las correas ya cargadas.
"""
import django.db.models.deletion
from django.db import migrations, models

AREA = "chancado"

# (tag, nombre, tipo)
EQUIPOS_NUEVOS = [
    ("TMP-025", "Apron Primario L1", "APRON"),
    ("TMP-026", "Apron Secundario L1", "APRON"),
    ("TMP-027", "Apron Secundario L2", "APRON"),
    ("TMP-028", "Apron Primario L4", "APRON"),
    ("TMP-029", "Picarroca L1", "PICARROCA"),
    ("TMP-030", "Picarroca L2", "PICARROCA"),
    ("TMP-031", "Picarroca L3", "PICARROCA"),
]

# ubicación técnica de la clasificación -> nombre del equipo
POR_UBICACION = {
    "CHSU-N1-CPR-CH1-AOG01": "Apron Primario L1",
    "CHSU-N1-CPR-CH1-AOG02": "Apron Secundario L1",
    "CHSU-N1-CPR-CH2-AOG02": "Apron Secundario L2",
    "CHSU-N1-CPR-CH4": "Apron Primario L4",
    "CHSU-N1-CPR-CH1-MPE01": "Picarroca L1",
    "CHSU-N1-CPR-CH2-MPE01": "Picarroca L2",
    "CHSU-N1-CPR-CH3-MPE01": "Picarroca L3",
    # Placas del buzón: se asigna a la correa existente Alimentador 2
    "CHSU-TP-TMG-CTR-CTR05-CH1": "Alimentador 2",
}


def asignar_equipos(apps, schema_editor):
    Area = apps.get_model("formularios_inspecciones", "Area")
    Equipo = apps.get_model("formularios_inspecciones", "Equipo")
    ClasificacionOT = apps.get_model("data_sap", "ClasificacionOT")

    pendientes = ClasificacionOT.objects.filter(equipo__isnull=True)
    if not pendientes.exists():
        return  # base nueva o ya asignada: no se crea nada

    area, _ = Area.objects.get_or_create(nombre=AREA)
    for tag, nombre, tipo in EQUIPOS_NUEVOS:
        Equipo.objects.get_or_create(nombre=nombre, defaults={"tag": tag, "area": area, "tipo": tipo})

    sin_asignar = []
    for c in pendientes:
        nombre = POR_UBICACION.get(c.ubicacion_tecnica or "")
        equipo = Equipo.objects.filter(nombre=nombre).first() if nombre else None
        if equipo is None:
            sin_asignar.append(f"{c.id_tipo_ot} {c.descripcion} ({c.ubicacion_tecnica})")
            continue
        c.equipo = equipo
        c.save(update_fields=["equipo"])

    if sin_asignar:
        raise RuntimeError(
            "Clasificaciones OT sin equipo que esta migración no sabe asignar; "
            "agrégalas a POR_UBICACION:\n  " + "\n  ".join(sin_asignar)
        )


class Migration(migrations.Migration):

    dependencies = [
        ("data_sap", "0006_ordensap_descripcion"),
        ("formularios_inspecciones", "0008_subcomponente_y_caracteristicas"),
    ]

    operations = [
        migrations.RunPython(asignar_equipos, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="clasificacionot",
            name="equipo",
            field=models.ForeignKey(
                db_column="id_equipo",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="clasificaciones_ot",
                to="formularios_inspecciones.equipo",
            ),
        ),
    ]
