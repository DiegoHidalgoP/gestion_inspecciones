"""Lectura del texto pegado desde SAP y comparación con ClasificacionOT."""
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from difflib import SequenceMatcher

# Similitud mínima para proponer una clasificación cuando no hay coincidencia exacta
UMBRAL_SUGERENCIA = 0.80
MAX_SUGERENCIAS = 3

# fecha  numero_sap  descripción   (separados por tabulación o espacios)
PATRON_LINEA = re.compile(r"^\s*(\S+)\s+(\S+)\s+(.+?)\s*$")


def normalizar(texto):
    """Mayúsculas, sin tildes y con espacios simples: 'Medición  cinta' -> 'MEDICION CINTA'."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(texto.upper().split())


def similitud(a, b):
    return SequenceMatcher(None, normalizar(a), normalizar(b)).ratio()


def comparar_descripcion(descripcion, clasificaciones):
    """Busca la clasificación cuya descripción coincide con la de la OT.

    Devuelve (clasificacion_exacta | None, [(clasificacion, similitud), ...]).
    La coincidencia exacta ignora mayúsculas, tildes y espacios repetidos.
    Si no hay exacta, entrega las más parecidas como sugerencias (no se asignan solas).
    """
    clave = normalizar(descripcion)
    for c in clasificaciones:
        if normalizar(c.descripcion) == clave:
            return c, []
    candidatas = sorted(
        ((c, similitud(descripcion, c.descripcion)) for c in clasificaciones),
        key=lambda par: par[1], reverse=True,
    )
    return None, [(c, s) for c, s in candidatas[:MAX_SUGERENCIAS] if s >= UMBRAL_SUGERENCIA]


def leer_fecha(texto):
    for formato in ("%d.%m.%Y", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    return None


@dataclass
class FilaOT:
    linea: int
    texto: str
    fecha: date | None = None
    numero_sap: str = ""
    descripcion: str = ""
    clasificacion: object = None          # ClasificacionOT asignada
    exacta: bool = False
    sugerencias: list = field(default_factory=list)
    errores: list = field(default_factory=list)
    existente: object = None              # OrdenSap ya registrada con ese número

    @property
    def estado(self):
        if self.errores:
            return "error"
        if self.existente:
            return "existe"
        if not self.clasificacion:
            return "sin_clasificacion"
        return "ok"


def analizar_texto(texto, clasificaciones, ordenes_existentes, asignaciones=None):
    """Convierte el texto pegado en filas validadas.

    asignaciones: {n° de línea: id_tipo_ot} elegidos a mano en la vista previa.
    """
    asignaciones = asignaciones or {}
    por_id = {c.id_tipo_ot: c for c in clasificaciones}
    filas, vistos = [], {}

    for n, linea in enumerate(texto.splitlines(), start=1):
        if not linea.strip():
            continue
        fila = FilaOT(linea=n, texto=linea.strip())
        filas.append(fila)

        m = PATRON_LINEA.match(linea)
        if not m:
            fila.errores.append("Formato no reconocido: se espera fecha, N° SAP y descripción.")
            continue
        txt_fecha, fila.numero_sap, fila.descripcion = m.groups()
        fila.descripcion = " ".join(fila.descripcion.split())

        fila.fecha = leer_fecha(txt_fecha)
        if not fila.fecha:
            fila.errores.append(f"Fecha inválida «{txt_fecha}» (formato dd.mm.aaaa).")
        if not fila.numero_sap.isdigit() or len(fila.numero_sap) > 12:
            fila.errores.append(f"N° SAP inválido «{fila.numero_sap}» (solo dígitos, máx. 12).")
        if len(fila.descripcion) > 200:
            fila.errores.append("La descripción supera los 200 caracteres.")
        if fila.numero_sap in vistos:
            fila.errores.append(f"N° SAP repetido en la línea {vistos[fila.numero_sap]}.")
        vistos.setdefault(fila.numero_sap, n)
        fila.existente = ordenes_existentes.get(fila.numero_sap)

        fila.clasificacion, fila.sugerencias = comparar_descripcion(fila.descripcion, clasificaciones)
        fila.exacta = fila.clasificacion is not None
        elegido = asignaciones.get(n)
        if elegido in por_id:
            fila.clasificacion = por_id[elegido]
            fila.exacta = normalizar(fila.clasificacion.descripcion) == normalizar(fila.descripcion)

    return filas
