"""Llena la pauta SOMA (.pptx) con los eventos de inspección de una OT.

Cómo se leen las tablas del PPT
-------------------------------
Cada lámina de actividades tiene una tabla con dos filas de encabezado:

    N° | COMPONENTES | DESCRIPCIÓN DE ACTIVIDAD | LIMITES PERMISIBLES | SI | NO | N/A | OBSERVACIÓN

Desde la tercera fila, cada fila corresponde, EN EL MISMO ORDEN que en la base, a:
  * una característica (caso normal: las viñetas van juntas en la celda de límites), o
  * una viñeta, cuando "LIMITES PERMISIBLES" ocupa dos columnas (tabla de frenos:
    una fila por cáliper).

El SI/NO/N/A de una fila-característica sigue la regla acordada: un NO en cualquier
viñeta => NO. Si la característica está incompleta, la fila queda en blanco.
"""
import io
import shutil
import subprocess
import tempfile
from copy import deepcopy
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from django.conf import settings
from pptx import Presentation

from data_sap.comparador import normalizar
from formularios_inspecciones.models import EventoInspeccion
from formularios_inspecciones.views import resultado_subcomponente

COLUMNA_POR_RESULTADO = {"SI": "SI", "NO": "NO", "NA": "N/A"}


class ErrorPlantilla(Exception):
    """La plantilla no calza con los puntos de inspección del equipo."""


# ---------------------------------------------------------------- tablas del PPT

@dataclass
class TablaActividades:
    lamina: int
    tabla: object                 # pptx.table.Table
    forma: object                 # GraphicFrame que contiene la tabla
    col_actividad: int
    col_limite: int | None        # sub-columna por viñeta (solo tablas de frenos)
    cols_cumple: dict             # {"SI": i, "NO": j, "N/A": k}
    col_obs: int
    por_vineta: bool
    filas: list = field(default_factory=list)   # índices de filas de datos


def _texto(celda):
    return normalizar(celda.text)


def buscar_tablas(prs):
    """Encuentra las tablas de actividades (las que tienen columnas SI / NO / N/A)."""
    tablas = []
    for n, lamina in enumerate(prs.slides, start=1):
        for forma in lamina.shapes:
            if not getattr(forma, "has_table", False) or not forma.has_table:
                continue
            t = forma.table
            if len(t.rows) < 3:
                continue
            fila0 = [_texto(c) for c in t.rows[0].cells]
            fila1 = [_texto(c) for c in t.rows[1].cells]
            cols_cumple = {e: fila1.index(e) for e in ("SI", "NO", "N/A") if e in fila1}
            if len(cols_cumple) != 3 or "OBSERVACION" not in fila0:
                continue
            col_lim = next((i for i, x in enumerate(fila0) if x.startswith("LIMITES")), None)
            por_vineta = col_lim is not None and t.cell(0, col_lim).span_width == 2
            col_act = next((i for i, x in enumerate(fila0) if x.startswith("DESCRIPCION")), 2)
            tablas.append(TablaActividades(
                lamina=n, tabla=t, forma=forma, col_actividad=col_act,
                col_limite=col_lim + 1 if por_vineta else None,
                cols_cumple=cols_cumple, col_obs=fila0.index("OBSERVACION"),
                por_vineta=por_vineta, filas=list(range(2, len(t.rows))),
            ))
    return tablas


# ---------------------------------------------------------------- escritura de celdas

A_RPR = "{http://schemas.openxmlformats.org/drawingml/2006/main}rPr"


def _formato_referencia(tabla):
    """Formato a copiar en celdas vacías, tomado de las filas de datos (no del encabezado).

    Devuelve (párrafo de una 'X' existente, rPr del texto de actividad).
    El párrafo completo conserva la alineación centrada y el tamaño de la X.
    """
    p_x = rpr_obs = None
    for f in tabla.filas:
        for i, celda in enumerate(tabla.tabla.rows[f].cells):
            for p in celda.text_frame.paragraphs:
                for r in p.runs:
                    # En la plantilla limpia las celdas SI conservan la letra vacía con su
                    # formato (centrada, tamaño de la X): sirve de molde aunque no tenga texto.
                    if i in tabla.cols_cumple.values() and p_x is None:
                        p_x = deepcopy(p._p)
                    if not r.text.strip():
                        continue
                    rpr = r._r.find(A_RPR)
                    if i == tabla.col_actividad and rpr_obs is None and rpr is not None:
                        rpr_obs = deepcopy(rpr)
    return p_x, rpr_obs


def marcar_x(celda, p_x):
    """Pone una X con el mismo formato que las X de la plantilla."""
    if p_x is None:
        escribir(celda, "X")
        return
    tf = celda.text_frame
    for p in list(tf.paragraphs):
        p._p.getparent().remove(p._p)
    nuevo = deepcopy(p_x)
    tf._txBody.append(nuevo)
    runs = tf.paragraphs[0].runs
    runs[0].text = "X"
    for r in runs[1:]:
        r._r.getparent().remove(r._r)


def escribir(celda, texto, rpr=None):
    """Reemplaza el texto de una celda conservando el formato existente."""
    tf = celda.text_frame
    for p in tf.paragraphs[1:]:                      # deja un solo párrafo
        p._p.getparent().remove(p._p)
    p = tf.paragraphs[0]
    if p.runs:
        p.runs[0].text = texto
        for r in p.runs[1:]:
            r._r.getparent().remove(r._r)
    elif texto:
        run = p.add_run()
        run.text = texto
        if rpr is not None:
            run._r.insert(0, deepcopy(rpr))


def limpiar(prs):
    """Borra las X y observaciones de todas las tablas de actividades."""
    for t in buscar_tablas(prs):
        for f in t.filas:
            for c in list(t.cols_cumple.values()) + [t.col_obs]:
                escribir(t.tabla.cell(f, c), "")
    return prs


# ---------------------------------------------------------------- llenado

@dataclass
class Resultado:
    contenido: bytes
    filas: int
    advertencias: list


def _obs_vineta(ev, con_descripcion):
    partes = []
    if ev.observacion:
        partes.append(ev.observacion.strip())
    temperaturas = " · ".join(
        f"{t.ubicacion.sigla} {t.valor_registrado:g} °C".replace(".", ",")
        for t in ev.temperaturas.all()
    )
    if temperaturas:
        partes.append(temperaturas)
    if ev.num_aviso:
        partes.append(f"Aviso {ev.num_aviso}")
    if not partes:
        return ""
    texto = " · ".join(partes)
    return f"{ev.caracteristica.descripcion}: {texto}" if con_descripcion else texto


def _parecido(texto_ppt, nombre_bd):
    """0..1: qué tanto se parece el texto de la fila del PPT al nombre en la base.

    Usa la proporción de palabras del nombre (4+ letras) que aparecen en el texto del
    PPT, o la similitud de texto si es mayor. Solo sirve para advertir descalces.
    """
    a, b = normalizar(texto_ppt), normalizar(nombre_bd)
    if not a or not b:
        return 0
    palabras = [p for p in b.replace("/", " ").split() if len(p) >= 4]
    cubiertas = sum(1 for p in palabras if p in a) / len(palabras) if palabras else 0
    return max(cubiertas, SequenceMatcher(None, a, b).ratio())


def _texto_fila(tabla, f):
    """Actividad + límites de la fila (la actividad puede venir de una celda combinada)."""
    t = tabla.tabla
    partes = [t.cell(f, tabla.col_actividad).text]
    col_lim = next((i for i, c in enumerate(t.rows[0].cells) if _texto(c).startswith("LIMITES")), None)
    if col_lim is not None:
        partes.append(t.cell(f, col_lim).text)
    # Celda combinada hacia abajo: el texto está en la primera fila del bloque
    r = f
    while not partes[0].strip() and r > 2:
        r -= 1
        partes[0] = t.cell(r, tabla.col_actividad).text
    return " ".join(partes)


def llenar_pauta(ot, equipo):
    """Devuelve el .pptx llenado para la OT y el equipo indicados."""
    pauta = ot.id_tipo_ot.pauta
    if pauta is None or not pauta.archivo:
        raise ErrorPlantilla("La clasificación de la OT no tiene un archivo .pptx de pauta cargado.")

    with pauta.archivo.open("rb") as f:
        prs = Presentation(io.BytesIO(f.read()))
    limpiar(prs)
    tablas = buscar_tablas(prs)
    if not tablas:
        raise ErrorPlantilla("El archivo de la pauta no tiene tablas de actividades (SI / NO / N/A).")

    subcomponentes = [
        sub
        for comp in equipo.componentes.order_by("id_componente").prefetch_related("subcomponentes__caracteristicas")
        if not comp.es_polines  # el registro de polines no tiene filas en la pauta SOMA
        for sub in comp.subcomponentes.order_by("id_subcomponente")
    ]
    if not subcomponentes:
        raise ErrorPlantilla(f"El equipo {equipo.nombre} no tiene puntos de inspección cargados.")
    eventos = {
        e.caracteristica_id: e
        for e in EventoInspeccion.objects.filter(
            ot=ot, caracteristica__subcomponente__componente__equipo=equipo)
        .select_related("caracteristica")
        .prefetch_related("temperaturas__ubicacion")
    }

    advertencias, usadas = [], 0
    cola = iter(subcomponentes)
    actual, vinetas_pendientes = None, []

    for t in tablas:
        p_x, rpr_obs = _formato_referencia(t)
        for f in t.filas:
            fila_txt = t.tabla.cell(f, t.col_actividad).text

            if t.por_vineta:
                if not vinetas_pendientes:
                    actual = next(cola, None)
                    if actual is None:
                        raise ErrorPlantilla(f"Lámina {t.lamina}: el PPT tiene más filas que puntos de inspección.")
                    vinetas_pendientes = list(actual.caracteristicas.all())
                caracteristica = vinetas_pendientes.pop(0)
                ev = eventos.get(caracteristica.id_caracteristica)
                resultado = ev.cumple if ev else None
                obs = _obs_vineta(ev, False) if ev else ""
                ref = t.tabla.cell(f, t.col_limite).text
                if _parecido(ref, caracteristica.descripcion.split(":")[0]) < 0.5:
                    advertencias.append(f"Lámina {t.lamina}, fila {f + 1}: «{ref.strip()}» ↔ «{caracteristica.descripcion}»")
            else:
                if vinetas_pendientes:
                    raise ErrorPlantilla(f"Lámina {t.lamina}: quedaron viñetas de «{actual.nombre}» sin fila.")
                actual = next(cola, None)
                if actual is None:
                    raise ErrorPlantilla(f"Lámina {t.lamina}: el PPT tiene más filas que puntos de inspección.")
                caracteristicas = list(actual.caracteristicas.all())
                evs = [eventos.get(c.id_caracteristica) for c in caracteristicas]
                r = resultado_subcomponente([e.cumple if e else "" for e in evs], len(caracteristicas))
                resultado = None if r == "INCOMPLETA" else r
                obs = "\n".join(o for o in (_obs_vineta(e, len(caracteristicas) > 1) for e in evs if e) if o)
                fila_txt = _texto_fila(t, f)
                if _parecido(fila_txt, actual.nombre) < 0.5:
                    advertencias.append(f"Lámina {t.lamina}, fila {f + 1}: «{fila_txt.strip()[:50]}» ↔ «{actual.nombre}»")

            usadas += 1
            if resultado:
                marcar_x(t.tabla.cell(f, t.cols_cumple[COLUMNA_POR_RESULTADO[resultado]]), p_x)
            escribir(t.tabla.cell(f, t.col_obs), obs, rpr_obs)

    if vinetas_pendientes or next(cola, None) is not None:
        raise ErrorPlantilla("Hay puntos de inspección del equipo que no tienen fila en el PPT.")

    salida = io.BytesIO()
    prs.save(salida)
    return Resultado(salida.getvalue(), usadas, advertencias)


# ---------------------------------------------------------------- PDF

def a_pdf(contenido_pptx, nombre="pauta"):
    """Convierte con LibreOffice (headless). Devuelve los bytes del PDF."""
    soffice = getattr(settings, "SOFFICE_PATH", None) or shutil.which("soffice")
    if not soffice or not Path(soffice).exists():
        raise ErrorPlantilla("No se encontró LibreOffice para generar el PDF.")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        origen = tmp / f"{nombre}.pptx"
        origen.write_bytes(contenido_pptx)
        perfil = (tmp / "perfil").as_uri()   # perfil propio: permite conversiones simultáneas
        subprocess.run(
            [soffice, f"-env:UserInstallation={perfil}", "--headless",
             "--convert-to", "pdf", "--outdir", str(tmp), str(origen)],
            check=True, timeout=180, capture_output=True,
        )
        return (tmp / f"{nombre}.pdf").read_bytes()
