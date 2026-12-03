"""Un polín puede tener varias condiciones en una misma inspección.

Quita UNIQUE(id_polin, id_inspeccion) de condiciones_polin.
Reversa: antes de volver a poner la restricción, junta las condiciones de un mismo
polín y evento en una sola ("A · B", máx. 120 caracteres).
"""
from django.db import migrations


def juntar_condiciones(apps, schema_editor):
    Condicion = apps.get_model("formularios_inspecciones", "CondicionPolin")
    grupos = {}
    for c in Condicion.objects.order_by("id_evento_condicion_polin"):
        grupos.setdefault((c.polin_id, c.evento_id), []).append(c)
    for lista in grupos.values():
        if len(lista) > 1:
            primera = lista[0]
            primera.condicion = " · ".join(c.condicion for c in lista)[:120]
            primera.save(update_fields=["condicion"])
            Condicion.objects.filter(pk__in=[c.pk for c in lista[1:]]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0015_condiciones_polin"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="condicionpolin",
            options={"ordering": ["polin", "evento", "id_evento_condicion_polin"],
                     "verbose_name": "condición de polín",
                     "verbose_name_plural": "condiciones de polines"},
        ),
        migrations.RemoveConstraint(
            model_name="condicionpolin",
            name="uq_condicion_polin_evento",
        ),
        # Solo actúa al revertir (se ejecuta antes de volver a crear la restricción)
        migrations.RunPython(migrations.RunPython.noop, juntar_condiciones),
    ]
