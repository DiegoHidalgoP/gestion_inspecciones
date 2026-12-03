"""La condición del polín pasa a tener historial (tabla condiciones_polin).

- Crea condiciones_polin: una condición por polín y evento de inspección.
- Traspasa la condición que tuviera cada polín al evento de su última actualización
  (el evento de "Polines con observación" de la OT con fecha = fecha_actualizacion).
- Quita polines_registrados.condicion.
- Renombra temperatura_polines.id_evento_polin -> id_evento_temperatura_polin.
"""
import django.db.models.deletion
from django.db import migrations, models


def traspasar(apps, schema_editor):
    Polin = apps.get_model("formularios_inspecciones", "PolinRegistrado")
    Evento = apps.get_model("formularios_inspecciones", "EventoInspeccion")
    Condicion = apps.get_model("formularios_inspecciones", "CondicionPolin")
    for p in Polin.objects.exclude(condicion=""):
        evento = (Evento.objects.filter(caracteristica_id=p.caracteristica_id,
                                        ot__fecha=p.fecha_actualizacion).order_by("-pk").first()
                  or Evento.objects.filter(caracteristica_id=p.caracteristica_id)
                  .order_by("-ot__fecha", "-pk").first())
        if evento:
            Condicion.objects.get_or_create(polin_id=p.pk, evento_id=evento.pk,
                                            defaults={"condicion": p.condicion})


def devolver(apps, schema_editor):
    """Reversa: la condición más reciente de cada polín vuelve a polines_registrados."""
    Polin = apps.get_model("formularios_inspecciones", "PolinRegistrado")
    Condicion = apps.get_model("formularios_inspecciones", "CondicionPolin")
    for p in Polin.objects.all():
        ultima = (Condicion.objects.filter(polin_id=p.pk)
                  .order_by("-evento__ot__fecha", "-pk").first())
        if ultima:
            Polin.objects.filter(pk=p.pk).update(condicion=ultima.condicion)


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0014_polinregistrado_condicion"),
    ]

    operations = [
        migrations.CreateModel(
            name="CondicionPolin",
            fields=[
                ("id_evento_condicion_polin", models.AutoField(primary_key=True, serialize=False)),
                ("condicion", models.CharField(help_text="Texto libre", max_length=120,
                                               verbose_name="condición")),
                ("evento", models.ForeignKey(db_column="id_inspeccion",
                                             on_delete=django.db.models.deletion.CASCADE,
                                             related_name="condiciones_polines",
                                             to="formularios_inspecciones.eventoinspeccion")),
                ("polin", models.ForeignKey(db_column="id_polin",
                                            on_delete=django.db.models.deletion.CASCADE,
                                            related_name="condiciones",
                                            to="formularios_inspecciones.polinregistrado")),
            ],
            options={
                "verbose_name": "condición de polín",
                "verbose_name_plural": "condiciones de polines",
                "db_table": "condiciones_polin",
                "ordering": ["polin", "evento"],
                "constraints": [models.UniqueConstraint(fields=("polin", "evento"),
                                                        name="uq_condicion_polin_evento")],
            },
        ),
        migrations.RunPython(traspasar, devolver),
        # Con default "" la reversa puede volver a crear la columna NOT NULL sobre filas existentes
        migrations.AlterField(
            model_name="polinregistrado",
            name="condicion",
            field=models.CharField(default="", help_text="Condición del polín, en texto libre",
                                   max_length=120, verbose_name="condición"),
        ),
        migrations.RemoveField(model_name="polinregistrado", name="condicion"),
        migrations.RenameField(model_name="temperaturapolin",
                               old_name="id_evento_polin", new_name="id_evento_temperatura_polin"),
    ]
