# formularios_inspecciones/models.py
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver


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

# El componente "Polines" no es checklist: lleva el registro de polines con observación
COMPONENTE_POLINES = "Polines"
CARACTERISTICA_POLINES = "Polines con observación"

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

    @property
    def es_polines(self):
        return self.nombre.strip().lower() == COMPONENTE_POLINES.lower()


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

# Pauta de las OT "INSPECCION ADI MEC POLINES" (no tiene .pptx: solo registro de polines)
PAUTA_POLINES = "INSPECCIÓN DE POLINES"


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
    # instance es un EventoImagen (las migraciones antiguas lo usaban con EventoInspeccion)
    ot = instance.evento.ot if hasattr(instance, "evento") else instance.ot
    return f"inspecciones/ot_{ot.numero_sap}/{filename}"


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

    class Meta:
        db_table = "evento_inspeccion"
        constraints = [
            models.UniqueConstraint(fields=["ot", "caracteristica"],
                                    name="uq_evento_ot_caracteristica"),
        ]

    def __str__(self):
        return f"{self.ot} - {self.caracteristica} - {self.cumple}"

# ===== Temperatura de poleas =====

class UbicacionTemperaturaPolea(models.Model):
    """Punto donde se mide temperatura (lado del pillow block) en una característica."""

    class Lado(models.TextChoices):
        DERECHO = "derecho", "Derecho"
        IZQUIERDO = "izquierdo", "Izquierdo"

    id_ubicacion_temperatura_poleas = models.AutoField(primary_key=True)
    caracteristica = models.ForeignKey(CaracteristicaSubcomponente,
                                       on_delete=models.PROTECT,
                                       related_name="ubicaciones_temperatura",
                                       db_column="id_caracteristica_subcomponente")
    lado = models.CharField(max_length=10, choices=Lado.choices)

    class Meta:
        db_table = "ubicacion_temperatura_poleas"
        ordering = ["caracteristica", "id_ubicacion_temperatura_poleas"]
        verbose_name = "ubicación de temperatura de polea"
        verbose_name_plural = "ubicaciones de temperatura de poleas"
        constraints = [
            models.UniqueConstraint(fields=["caracteristica", "lado"],
                                    name="uq_ubicacion_temp_caracteristica_lado"),
        ]

    def __str__(self):
        return f"{self.caracteristica.subcomponente} / lado {self.lado}"

    @property
    def sigla(self):
        return "LD" if self.lado == self.Lado.DERECHO else "LI"


class EventoTemperaturaPolea(models.Model):
    """Temperatura medida en una ubicación durante un evento de inspección."""

    id_temperatura_poleas = models.AutoField(primary_key=True)
    evento = models.ForeignKey(EventoInspeccion, on_delete=models.CASCADE,
                               related_name="temperaturas", db_column="id_inspeccion")
    ubicacion = models.ForeignKey(UbicacionTemperaturaPolea, on_delete=models.PROTECT,
                                  related_name="registros",
                                  db_column="id_ubicacion_temperatura_poleas")
    valor_registrado = models.FloatField(help_text="°C")

    class Meta:
        db_table = "evento_temperatura_poleas"
        ordering = ["evento", "ubicacion"]
        verbose_name = "temperatura de polea"
        verbose_name_plural = "temperaturas de poleas"
        constraints = [
            models.UniqueConstraint(fields=["evento", "ubicacion"],
                                    name="uq_temperatura_evento_ubicacion"),
        ]

    def clean(self):
        if (self.evento_id and self.ubicacion_id
                and self.ubicacion.caracteristica_id != self.evento.caracteristica_id):
            raise ValidationError("La ubicación no corresponde a la característica del evento.")

    def __str__(self):
        return f"{self.evento} - {self.ubicacion.sigla} {self.valor_registrado:g} °C"


# ===== Imágenes de respaldo de la inspección =====

class EventoImagen(models.Model):
    """Una imagen de respaldo de un evento de inspección (puede haber varias)."""

    id_evento_imagen = models.AutoField(primary_key=True)
    evento = models.ForeignKey(EventoInspeccion, on_delete=models.CASCADE,
                               related_name="imagenes", db_column="id_inspeccion")
    caracteristica = models.ForeignKey(CaracteristicaSubcomponente,
                                       on_delete=models.PROTECT,
                                       related_name="imagenes",
                                       db_column="id_caracteristica_subcomponente")
    imagen = models.ImageField(upload_to=ruta_imagen_inspeccion, max_length=255,
                               null=True, blank=True)

    class Meta:
        db_table = "evento_imagen"
        ordering = ["evento", "id_evento_imagen"]
        verbose_name = "imagen de inspección"
        verbose_name_plural = "imágenes de inspección"

    def save(self, *args, **kwargs):
        # La característica siempre es la del evento
        if self.evento_id:
            self.caracteristica_id = self.evento.caracteristica_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.evento} - {self.imagen.name if self.imagen else 'sin archivo'}"


@receiver(post_delete, sender=EventoImagen)
def borrar_archivo_imagen(sender, instance, **kwargs):
    """Al borrar la fila (también en cascada) se borra el archivo, una vez confirmada la transacción."""
    if instance.imagen:
        nombre, storage = instance.imagen.name, instance.imagen.storage
        transaction.on_commit(lambda: storage.delete(nombre))


# ===== Avisos registrados en SAP =====

class AvisoRegistrado(models.Model):
    """Aviso de SAP levantado por un hallazgo en una característica, detectado en una OT."""

    id_aviso = models.AutoField(primary_key=True)
    caracteristica = models.ForeignKey(CaracteristicaSubcomponente, on_delete=models.PROTECT,
                                       related_name="avisos", db_column="id_caracteristica")
    ot = models.ForeignKey("data_sap.OrdenSap", on_delete=models.PROTECT,
                           related_name="avisos", db_column="id_ot",
                           help_text="OT en que se detectó")
    num_aviso = models.CharField("N° de aviso", max_length=12, unique=True)
    descripcion = models.CharField("descripción", max_length=255, blank=True)

    class Meta:
        db_table = "avisos_registrados"
        ordering = ["-id_aviso"]
        verbose_name = "aviso registrado"
        verbose_name_plural = "avisos registrados"

    def __str__(self):
        return f"Aviso {self.num_aviso}"


# ===== Polines con observación =====

class PolinRegistrado(models.Model):
    """Un polín con observación, ubicado por mesa, estación y posición."""

    id_polin = models.AutoField(primary_key=True)
    caracteristica = models.ForeignKey(CaracteristicaSubcomponente, on_delete=models.PROTECT,
                                       related_name="polines", db_column="id_caracteristica")
    aviso = models.ForeignKey(AvisoRegistrado, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="polines", db_column="id_aviso")
    mesa = models.PositiveIntegerField()
    estacion = models.PositiveIntegerField("estación")
    posicion = models.CharField("posición", max_length=60)
    fecha_inicio = models.DateField(help_text="Fecha de la OT en que se registró por primera vez")
    fecha_actualizacion = models.DateField("fecha de actualización",
                                           help_text="Fecha de la última OT que lo actualizó")
    observacion = models.TextField("observación", null=True, blank=True)

    class Meta:
        db_table = "polines_registrados"
        ordering = ["caracteristica", "mesa", "estacion", "posicion"]
        verbose_name = "polín registrado"
        verbose_name_plural = "polines registrados"
        constraints = [
            models.UniqueConstraint(fields=["caracteristica", "mesa", "estacion", "posicion"],
                                    name="uq_polin_ubicacion"),
        ]

    def __str__(self):
        return f"Mesa {self.mesa} · Est. {self.estacion} · {self.posicion}"


class TemperaturaPolin(models.Model):
    """Temperatura de un polín registrado, medida en un evento de inspección."""

    id_evento_temperatura_polin = models.AutoField(primary_key=True)
    polin = models.ForeignKey(PolinRegistrado, on_delete=models.CASCADE,
                              related_name="temperaturas", db_column="id_polin")
    evento = models.ForeignKey(EventoInspeccion, on_delete=models.CASCADE,
                               related_name="temperaturas_polines", db_column="id_inspeccion")
    temperatura = models.FloatField(help_text="°C")

    class Meta:
        db_table = "temperatura_polines"
        ordering = ["polin", "evento"]
        verbose_name = "temperatura de polín"
        verbose_name_plural = "temperaturas de polines"
        constraints = [
            models.UniqueConstraint(fields=["polin", "evento"], name="uq_temperatura_polin_evento"),
        ]

    def __str__(self):
        return f"{self.polin} - {self.temperatura:g} °C"


class CondicionPolin(models.Model):
    """Una condición de un polín registrado, anotada en un evento de inspección (historial).
    Puede haber varias por polín y evento."""

    id_evento_condicion_polin = models.AutoField(primary_key=True)
    polin = models.ForeignKey(PolinRegistrado, on_delete=models.CASCADE,
                              related_name="condiciones", db_column="id_polin")
    evento = models.ForeignKey(EventoInspeccion, on_delete=models.CASCADE,
                               related_name="condiciones_polines", db_column="id_inspeccion")
    condicion = models.CharField("condición", max_length=120, help_text="Texto libre")

    class Meta:
        db_table = "condiciones_polin"
        # Un polín puede tener varias condiciones en el mismo evento
        ordering = ["polin", "evento", "id_evento_condicion_polin"]
        verbose_name = "condición de polín"
        verbose_name_plural = "condiciones de polines"

    def __str__(self):
        return f"{self.polin} - {self.condicion}"
