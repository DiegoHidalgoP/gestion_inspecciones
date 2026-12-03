"""Ajusta el modelo al nuevo diagrama ER, conservando los datos.

    caracteristicas_componentes  ->  subcomponente
        id_caracteristica        ->  id_subcomponente
    limites_permisibles          ->  caracteristicas_subcomponente
        id_limite                ->  id_caracteristica
        id_caracteristica (FK)   ->  id_subcomponente
    evento_inspeccion.id_limite  ->  evento_inspeccion.id_caracteristica
    UNIQUE(id_ot, id_limite)     ->  UNIQUE(id_ot, id_caracteristica)

Todo son renombres: las filas existentes se mantienen.
"""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("formularios_inspecciones", "0007_mover_ot_a_data_sap"),
        ("data_sap", "0005_rename_tipo_ot_ordensap_id_tipo_ot"),
    ]

    operations = [
        # La restricción única vieja usa el campo "limite"; se quita primero.
        migrations.RemoveConstraint(
            model_name="eventoinspeccion",
            name="uq_evento_ot_limite",
        ),

        # ----- CaracteristicaComponente -> Subcomponente -----
        migrations.RenameModel("CaracteristicaComponente", "Subcomponente"),
        migrations.AlterModelTable("subcomponente", "subcomponente"),
        migrations.RenameField("subcomponente", "id_caracteristica", "id_subcomponente"),
        migrations.AlterField(
            model_name="subcomponente",
            name="componente",
            field=models.ForeignKey(
                db_column="id_componente",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="subcomponentes",
                to="formularios_inspecciones.componente",
            ),
        ),

        # ----- LimitePermisible -> CaracteristicaSubcomponente -----
        migrations.RenameModel("LimitePermisible", "CaracteristicaSubcomponente"),
        migrations.AlterModelTable("caracteristicasubcomponente", "caracteristicas_subcomponente"),
        # Primero se libera el nombre de columna id_caracteristica (la FK)...
        migrations.RenameField("caracteristicasubcomponente", "caracteristica", "subcomponente"),
        migrations.AlterField(
            model_name="caracteristicasubcomponente",
            name="subcomponente",
            field=models.ForeignKey(
                db_column="id_subcomponente",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="caracteristicas",
                to="formularios_inspecciones.subcomponente",
            ),
        ),
        # ...y después la PK id_limite pasa a llamarse id_caracteristica.
        migrations.RenameField("caracteristicasubcomponente", "id_limite", "id_caracteristica"),
        migrations.AlterModelOptions(
            name="caracteristicasubcomponente",
            options={"ordering": ["subcomponente", "orden"]},
        ),

        # ----- EventoInspeccion.limite -> caracteristica -----
        migrations.RenameField("eventoinspeccion", "limite", "caracteristica"),
        migrations.AlterField(
            model_name="eventoinspeccion",
            name="caracteristica",
            field=models.ForeignKey(
                db_column="id_caracteristica",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="eventos",
                to="formularios_inspecciones.caracteristicasubcomponente",
            ),
        ),
        migrations.AddConstraint(
            model_name="eventoinspeccion",
            constraint=models.UniqueConstraint(
                fields=("ot", "caracteristica"),
                name="uq_evento_ot_caracteristica",
            ),
        ),
    ]
