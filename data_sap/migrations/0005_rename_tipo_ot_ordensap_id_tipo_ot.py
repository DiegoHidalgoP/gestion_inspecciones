from django.db import migrations


class Migration(migrations.Migration):
    """Renombra la FK de OrdenSap: tipo_ot -> id_tipo_ot.

    Solo cambia el nombre en Python; la columna en MySQL ya se llamaba
    id_tipo_ot (db_column), así que no se ejecuta SQL sobre los datos.
    """

    dependencies = [
        ("data_sap", "0004_quitar_descripcion_ordensap"),
    ]

    operations = [
        migrations.RenameField(
            model_name="ordensap",
            old_name="tipo_ot",
            new_name="id_tipo_ot",
        ),
    ]
