from django.db import models


# ===== Clasificación de las OT =====

class ClasificacionOT(models.Model):
    id_tipo_ot = models.AutoField(primary_key=True)
    pauta = models.ForeignKey("formularios_inspecciones.TipoPauta", on_delete=models.PROTECT,
                              null=True, blank=True,
                              related_name="clasificaciones", db_column="id_pauta")
    equipo = models.ForeignKey("formularios_inspecciones.Equipo", on_delete=models.PROTECT,
                               related_name="clasificaciones_ot", db_column="id_equipo")
    descripcion = models.CharField(max_length=200)
    inspectores = models.CharField(max_length=100)
    ubicacion_tecnica = models.CharField(max_length=40, null=True, blank=True)
    tag = models.CharField(max_length=50, null=True, blank=True)
    estatus = models.CharField(max_length=50, null=True, blank=True)
    personas = models.IntegerField(null=True, blank=True)
    hh = models.IntegerField(null=True, blank=True)

    class Meta:
        db_table = "clasificacion_ot"

    def __str__(self):
        return f"{self.descripcion} ({self.inspectores})"


# ===== Órdenes de trabajo SAP =====

class OrdenSap(models.Model):
    id_ot = models.AutoField(primary_key=True)
    id_tipo_ot = models.ForeignKey(ClasificacionOT, on_delete=models.PROTECT,
                                related_name="ordenes", db_column="id_tipo_ot")
    numero_sap = models.CharField(max_length=12, unique=True)
    descripcion = models.CharField(max_length=200)
    fecha = models.DateField()

    class Meta:
        db_table = "ordenes_sap"
        ordering = ["-fecha"]

    def __str__(self):
        return f"OT {self.numero_sap}"
