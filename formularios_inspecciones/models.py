# formularios_inspecciones/models.py
from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models


# ===== Áreas y equipos =====

class Area(models.Model):
    id_area = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100)

    class Meta:
        db_table = "areas"

    def __str__(self):
        return self.nombre


class Equipo(models.Model):
    id_equipo = models.AutoField(primary_key=True)
    area = models.ForeignKey(Area, on_delete=models.PROTECT,
                             related_name="equipos", db_column="id_area")
    tag = models.CharField(max_length=50, unique=True)
    nombre = models.CharField(max_length=150, unique=True)
    tipo = models.CharField(max_length=30)

    class Meta:
        db_table = "equipos"

    def __str__(self):
        return f"{self.tag} - {self.nombre}"


class Correa(models.Model):
    id_correa = models.AutoField(primary_key=True)
    equipo = models.OneToOneField(Equipo, on_delete=models.CASCADE,
                                  related_name="correa", db_column="id_equipo")
    ancho = models.IntegerField()
    grosor = models.IntegerField()
    velocidad = models.DecimalField(max_digits=6, decimal_places=2)
    num_poleas = models.IntegerField()

    class Meta:
        db_table = "correas"

    def __str__(self):
        return f"Correa {self.equipo.tag}"


class ApronFeeder(models.Model):
    id_apron = models.AutoField(primary_key=True)
    equipo = models.OneToOneField(Equipo, on_delete=models.CASCADE,
                                  related_name="apron", db_column="id_equipo")
    ancho = models.IntegerField()
    grosor = models.IntegerField()
    velocidad = models.DecimalField(max_digits=6, decimal_places=2)
    num_sprocket = models.IntegerField()

    class Meta:
        db_table = "apronfeeder"

    def __str__(self):
        return f"Apron {self.equipo.tag}"


# ===== Componentes, subcomponentes y características =====

class Componente(models.Model):
    id_componente = models.AutoField(primary_key=True)
    equipo = models.ForeignKey(Equipo, on_delete=models.PROTECT,
                               related_name="componentes", db_column="id_equipo")
    nombre = models.CharField(max_length=150)
    clasificacion = models.CharField(max_length=100)

    class Meta:
        db_table = "componentes"

    def __str__(self):
        return f"{self.equipo.tag} / {self.nombre}"


class Subcomponente(models.Model):
    id_subcomponente = models.AutoField(primary_key=True)
    componente = models.ForeignKey(Componente, on_delete=models.PROTECT,
                                   related_name="subcomponentes",
                                   db_column="id_componente")
    nombre = models.CharField(max_length=150)

    class Meta:
        db_table = "subcomponente"

    def __str__(self):
        return f"{self.componente} / {self.nombre}"


class CaracteristicaSubcomponente(models.Model):
    """Punto inspeccionable de un subcomponente (ej. Caliper A..F)."""

    id_caracteristica = models.AutoField(primary_key=True)
    subcomponente = models.ForeignKey(Subcomponente, on_delete=models.PROTECT,
                                      related_name="caracteristicas",
                                      db_column="id_subcomponente")
    descripcion = models.CharField(max_length=200)
    orden = models.IntegerField(default=0)

    class Meta:
        db_table = "caracteristicas_subcomponente"
        ordering = ["subcomponente", "orden"]

    def __str__(self):
        return f"{self.subcomponente} / {self.descripcion}"


# ===== Tipos de pauta =====

class TipoPauta(models.Model):
    id_pauta = models.AutoField(primary_key=True)
    descripcion = models.CharField(max_length=200)
    archivo = models.FileField(
        upload_to="pautas/",
        blank=True,  # opcional mientras no exista el .pptx base
        validators=[FileExtensionValidator(["pptx"])],
        help_text="Archivo .pptx base de la pauta",
    )

    class Meta:
        db_table = "tipos_pauta"

    def __str__(self):
        return self.descripcion


# ===== Inspección =====

def ruta_imagen_inspeccion(instance, filename):
    return f"inspecciones/ot_{instance.ot.numero_sap}/{filename}"


class EventoInspeccion(models.Model):

    class Cumple(models.TextChoices):
        SI = "SI", "Sí"
        NO = "NO", "No"
        NA = "NA", "No aplica"

    id_inspeccion = models.AutoField(primary_key=True)
    caracteristica = models.ForeignKey(CaracteristicaSubcomponente,
                                       on_delete=models.PROTECT,
                                       related_name="eventos",
                                       db_column="id_caracteristica")
    ot = models.ForeignKey("data_sap.OrdenSap", on_delete=models.PROTECT,
                           related_name="eventos", db_column="id_ot")
    cumple = models.CharField(max_length=2, choices=Cumple.choices)
    observacion = models.TextField(null=True, blank=True)
    num_aviso = models.CharField(max_length=12, null=True, blank=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                related_name="inspecciones", db_column="id_usuario")
    fecha_registro = models.DateTimeField(auto_now_add=True)
    imagen = models.ImageField(upload_to=ruta_imagen_inspeccion,
                               null=True, blank=True)

    class Meta:
        db_table = "evento_inspeccion"
        constraints = [
            models.UniqueConstraint(fields=["ot", "caracteristica"],
                                    name="uq_evento_ot_caracteristica"),
        ]

    def __str__(self):
        return f"{self.ot} - {self.caracteristica} - {self.cumple}"