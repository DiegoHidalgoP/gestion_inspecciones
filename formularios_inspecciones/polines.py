"""Registro de polines con observación: lógica común al formulario de las OT de
polines y a la sección "Polines" de la pauta CP01.

Historial: la condición (condiciones_polin) y la temperatura (temperatura_polines)
se guardan por polín y por evento de inspección; la observación vive en el polín.

Campos del formulario:
  polin_obs_<id_polin>, polin_cond_<id_polin>, polin_aviso_<id_polin>,
  polin_temp_<id_polin>                               polines ya registrados
                                                      (cond y temp: de esta OT, opcionales;
                                                       polin_cond_<id> puede repetirse: varias
                                                       condiciones en la misma OT)
  polnuevo_mesa_<n>, polnuevo_estacion_<n>,
  polnuevo_posicion_<n>, polnuevo_cond_<n> (repetible), polnuevo_obs_<n>, polnuevo_aviso_<n>,
  polnuevo_temp_<n>                                   polines nuevos (n = 0, 1, ...)
"""
import json
from dataclasses import dataclass, field

from .models import (CARACTERISTICA_POLINES, COMPONENTE_POLINES, AvisoRegistrado,
                     CaracteristicaSubcomponente, CondicionPolin, EventoInspeccion,
                     PolinRegistrado, TemperaturaPolin)

TEMP_MIN, TEMP_MAX = -40, 250  # °C aceptados
CAMPOS_NUEVO = ("mesa", "estacion", "posicion", "cond", "obs", "temp", "aviso")
MAX_CONDICION = 120   # caracteres por condición
MAX_CONDICIONES = 10  # condiciones por polín en una misma OT


def caracteristica_polines(equipo):
    """La característica "Polines con observación" del equipo, o None si no está cargada."""
    return (CaracteristicaSubcomponente.objects
            .filter(subcomponente__componente__equipo=equipo,
                    subcomponente__componente__nombre__iexact=COMPONENTE_POLINES,
                    descripcion=CARACTERISTICA_POLINES)
            .first())


def _texto_temp(valor):
    return f"{valor:g}".replace(".", ",") if valor is not None else ""


def _leer_temp(texto):
    try:
        valor = float(texto.replace(",", "."))
    except ValueError:
        return None
    return valor if TEMP_MIN <= valor <= TEMP_MAX else None


def _leer_entero(texto):
    return int(texto) if texto.isdigit() else None


def _historial(registros, evento, ot):
    """(registro de esta OT, registro más reciente de otra OT, sea anterior o posterior)."""
    ordenados = sorted(registros, key=lambda x: (x.evento.ot.fecha, x.pk))
    actual = next((x for x in ordenados if evento and x.evento_id == evento.pk), None)
    otros = [x for x in ordenados if x is not actual]
    return actual, (otros[-1] if otros else None)


def _historial_lista(registros, evento, ot):
    """Como _historial, pero agrupando por evento: varias condiciones por OT.

    Devuelve ([condiciones de esta OT], [condiciones de la OT más reciente distinta de esta],
    fecha de esa OT).
    """
    por_evento = {}
    for x in registros:
        por_evento.setdefault(x.evento_id, []).append(x)
    actuales = sorted(por_evento.pop(evento.pk, []) if evento else [], key=lambda x: x.pk)
    if not por_evento:
        return actuales, [], None
    ultimo = max(por_evento.values(), key=lambda g: (g[0].evento.ot.fecha, g[0].evento_id))
    return actuales, sorted(ultimo, key=lambda x: x.pk), ultimo[0].evento.ot.fecha


def _leer_condiciones(post, nombre):
    """Condiciones no vacías de un campo repetible, sin duplicados y en orden."""
    vistas, lista = set(), []
    for texto in post.getlist(nombre):
        texto = " ".join(texto.split())
        if texto and texto.upper() not in vistas:
            vistas.add(texto.upper())
            lista.append(texto)
    return lista


def _validar_condiciones(conds, err):
    if len(conds) > MAX_CONDICIONES:
        err.append(f"Máximo {MAX_CONDICIONES} condiciones por polín en una OT.")
    if any(len(c) > MAX_CONDICION for c in conds):
        err.append(f"Cada condición admite hasta {MAX_CONDICION} caracteres.")


def _validar_aviso(num, err):
    if num and not (num.isdigit() and len(num) <= 12):
        err.append("El N° de aviso debe tener solo dígitos (máx. 12).")


def _aviso(num, reg, polin):
    """El aviso con ese número (se crea en esta OT si no existe), o None si num está vacío."""
    if not num:
        return None
    aviso, _ = AvisoRegistrado.objects.get_or_create(
        num_aviso=num,
        defaults={"caracteristica": reg.caracteristica, "ot": reg.ot,
                  "descripcion": f"Polín mesa {polin.mesa}, estación {polin.estacion}, {polin.posicion}"})
    return aviso


def _clave(mesa, estacion, posicion):
    return (mesa, estacion, " ".join(posicion.upper().split()))


@dataclass
class RegistroPolines:
    """Lo enviado en el formulario, ya validado (o con sus errores)."""
    caracteristica: object
    ot: object
    evento: object = None
    existentes: list = field(default_factory=list)   # [{polin, obs, cond, temp, ultima_*, errores}]
    nuevos: list = field(default_factory=list)       # [{mesa, estacion, posicion, obs, temp, errores}]

    @property
    def errores(self):
        return sum(1 for f in self.existentes + self.nuevos if f["errores"])

    @property
    def hay_cambios(self):
        return any(f["cambio"] for f in self.existentes) or bool(self.nuevos)


def armar(caracteristica, ot, post=None):
    """Arma el registro de polines para mostrar (post=None) o validar (post=request.POST)."""
    evento = (EventoInspeccion.objects.filter(ot=ot, caracteristica=caracteristica).first())
    reg = RegistroPolines(caracteristica=caracteristica, ot=ot, evento=evento)

    polines = list(caracteristica.polines.select_related("aviso")
                   .prefetch_related("temperaturas__evento__ot", "condiciones__evento__ot"))
    claves = {_clave(p.mesa, p.estacion, p.posicion) for p in polines}

    for p in polines:
        temp_actual, temp_ultima = _historial(p.temperaturas.all(), evento, ot)
        cond_actuales, cond_ultimas, fecha_cond = _historial_lista(p.condiciones.all(), evento, ot)
        antes = [c.condicion for c in cond_actuales]
        fila = {
            "polin": p,
            "ultima_temp": temp_ultima,
            "ultimas_cond": [c.condicion for c in cond_ultimas],
            "ultimas_cond_json": json.dumps([c.condicion for c in cond_ultimas], ensure_ascii=False),
            "fecha_ultimas_cond": fecha_cond,
            "obs": p.observacion or "",
            "conds": antes,
            "aviso": p.aviso.num_aviso if p.aviso else "",
            "temp": _texto_temp(temp_actual.temperatura) if temp_actual else "",
            "errores": [],
            "cambio": False,
        }
        if post is not None:
            obs = post.get(f"polin_obs_{p.id_polin}", p.observacion or "").strip()
            conds = _leer_condiciones(post, f"polin_cond_{p.id_polin}")
            temp = post.get(f"polin_temp_{p.id_polin}", "").strip()
            aviso = post.get(f"polin_aviso_{p.id_polin}", fila["aviso"]).strip()
            fila.update(obs=obs, conds=conds, temp=temp, aviso=aviso)
            _validar_condiciones(conds, fila["errores"])
            _validar_aviso(aviso, fila["errores"])
            if temp and _leer_temp(temp) is None:
                fila["errores"].append(f"Temperatura: número entre {TEMP_MIN} y {TEMP_MAX} °C.")
            valor = _leer_temp(temp) if temp else None
            fila["valor"] = valor
            fila["cambio"] = ((obs or None) != (p.observacion or None)
                              or conds != antes
                              or aviso != (p.aviso.num_aviso if p.aviso else "")
                              or valor != (temp_actual.temperatura if temp_actual else None))
        reg.existentes.append(fila)

    if post is not None:
        indices = sorted({int(k.rsplit("_", 1)[1]) for k in post
                          if k.startswith("polnuevo_mesa_") and k.rsplit("_", 1)[1].isdigit()})
        for n in indices:
            datos = {c: post.get(f"polnuevo_{c}_{n}", "").strip() for c in CAMPOS_NUEVO if c != "cond"}
            datos["conds"] = _leer_condiciones(post, f"polnuevo_cond_{n}")
            if not any(datos.values()):
                continue  # fila vacía
            err = []
            mesa, estacion = _leer_entero(datos["mesa"]), _leer_entero(datos["estacion"])
            if mesa is None:
                err.append("Mesa: número entero.")
            if estacion is None:
                err.append("Estación: número entero.")
            if not datos["posicion"]:
                err.append("Indica la posición.")
            elif len(datos["posicion"]) > 60:
                err.append("La posición admite hasta 60 caracteres.")
            if not datos["conds"]:
                err.append("Indica al menos una condición del polín.")
            _validar_condiciones(datos["conds"], err)
            _validar_aviso(datos["aviso"], err)
            if datos["temp"] and _leer_temp(datos["temp"]) is None:
                err.append(f"Temperatura: número entre {TEMP_MIN} y {TEMP_MAX} °C.")
            if mesa is not None and estacion is not None and datos["posicion"]:
                clave = _clave(mesa, estacion, datos["posicion"])
                if clave in claves:
                    err.append("Ese polín (mesa, estación y posición) ya está registrado.")
                claves.add(clave)
            reg.nuevos.append({**datos, "n": n, "errores": err,
                               "valores": (mesa, estacion, _leer_temp(datos["temp"]) if datos["temp"] else None)})
    return reg


def guardar(reg, usuario):
    """Guarda el registro validado. Llamar dentro de una transacción y solo si reg.errores == 0.

    Devuelve la cantidad de polines creados o actualizados.
    """
    if not reg.hay_cambios:
        return 0
    ot, fecha = reg.ot, reg.ot.fecha
    evento = reg.evento or EventoInspeccion(ot=ot, caracteristica=reg.caracteristica)
    evento.usuario = usuario
    evento.cumple = EventoInspeccion.Cumple.NO  # hay polines con observación
    evento.save()

    tocados = 0
    for f in reg.existentes:
        if not f["cambio"]:
            continue
        p = f["polin"]
        p.observacion = f["obs"] or None
        p.aviso = _aviso(f["aviso"], reg, p)
        p.fecha_actualizacion = max(p.fecha_actualizacion, fecha)
        p.save(update_fields=["observacion", "aviso", "fecha_actualizacion"])
        # Condiciones y temperatura de esta OT: vacías => sin registro en esta OT
        CondicionPolin.objects.filter(polin=p, evento=evento).delete()
        CondicionPolin.objects.bulk_create(
            CondicionPolin(polin=p, evento=evento, condicion=c) for c in f["conds"])
        if f["valor"] is None:
            TemperaturaPolin.objects.filter(polin=p, evento=evento).delete()
        else:
            TemperaturaPolin.objects.update_or_create(polin=p, evento=evento,
                                                      defaults={"temperatura": f["valor"]})
        tocados += 1

    for f in reg.nuevos:
        mesa, estacion, temp = f["valores"]
        p = PolinRegistrado.objects.create(
            caracteristica=reg.caracteristica, mesa=mesa, estacion=estacion,
            posicion=" ".join(f["posicion"].split()), observacion=f["obs"] or None,
            fecha_inicio=fecha, fecha_actualizacion=fecha)
        if f["aviso"]:
            p.aviso = _aviso(f["aviso"], reg, p)
            p.save(update_fields=["aviso"])
        CondicionPolin.objects.bulk_create(
            CondicionPolin(polin=p, evento=evento, condicion=c) for c in f["conds"])
        if temp is not None:
            TemperaturaPolin.objects.create(polin=p, evento=evento, temperatura=temp)
        tocados += 1

    total = reg.caracteristica.polines.count()
    evento.observacion = f"{total} polín(es) con observación registrados."
    evento.save(update_fields=["observacion"])
    return tocados
