"""Backtesting de torneo: el Monte Carlo contra lo que paso (RF-014 nivel 0+1+2+3, ADR-010)."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from horizonte_de_gol.domain.backtesting.metricas import P_MINIMA
from horizonte_de_gol.domain.entities import (
    RONDAS,
    DefinicionTorneo,
    Equipo,
    Partido,
    ResultadoTorneo,
)

ClavePartido = tuple[date, str, str]
"""(fecha, local, visitante): identifica un partido para buscar su definicion por penales."""


@dataclass(frozen=True)
class RecorridoReal:
    """Quien jugo cada ronda de la llave en la realidad, y quien salio campeon."""

    clasificados: frozenset[Equipo]
    participantes: Mapping[str, frozenset[Equipo]]
    finalistas: tuple[Equipo, Equipo]
    campeon: Equipo


def _ganador(partido: Partido, penales: Mapping[ClavePartido, str]) -> Equipo:
    gl, gv = partido.goles_local, partido.goles_visitante
    if gl is None or gv is None:
        raise ValueError(f"Partido sin resultado en la llave: {partido}")
    if gl != gv:
        return partido.equipo_local if gl > gv else partido.equipo_visitante
    clave = (partido.fecha, partido.equipo_local.nombre, partido.equipo_visitante.nombre)
    if clave not in penales:
        raise ValueError(
            f"{clave[1]} {gl}-{gv} {clave[2]} ({clave[0]}) termino empatado y no hay "
            "definicion por penales para saber quien paso."
        )
    return Equipo(penales[clave])


def recorrido_real(
    definicion: DefinicionTorneo,
    partidos_llave: Sequence[Partido],
    penales: Mapping[ClavePartido, str],
) -> RecorridoReal:
    """Reconstruye las rondas reales a partir de los partidos eliminatorios jugados.

    Los partidos se toman en orden de fecha y se reparten por ronda segun la
    cantidad de cruces de cada una en la llave. Un partido extra antes de la
    final entre perdedores de semis (tercer puesto) se ignora. Cada ronda tiene
    que estar formada exactamente por los ganadores de la anterior.

    Raises:
        ValueError: si los partidos no encajan con la llave o falta un resultado.
    """
    rondas = [r for r in RONDAS if any(c.ronda == r for c in definicion.llave)]
    tamanos = {r: sum(c.ronda == r for c in definicion.llave) for r in rondas}
    pendientes = sorted(partidos_llave, key=lambda p: p.fecha)
    participantes: dict[str, frozenset[Equipo]] = {}
    ganadores: set[Equipo] | None = None
    perdedores: set[Equipo] = set()
    for ronda in rondas:
        n = tamanos[ronda]
        if ganadores is None:
            tanda, pendientes = pendientes[:n], pendientes[n:]
        else:
            # Los cruces de la ronda son los partidos entre ganadores de la anterior; un
            # partido entre perdedores (tercer puesto) se descarta.
            tanda = [p for p in pendientes if {p.equipo_local, p.equipo_visitante} <= ganadores][:n]
            ultima = max((p.fecha for p in tanda), default=None)
            extras = [
                p for p in pendientes if p not in tanda and ultima is not None and p.fecha < ultima
            ]
            if any(not {p.equipo_local, p.equipo_visitante} <= perdedores for p in extras):
                raise ValueError(f"Los partidos de {ronda} no encajan con la llave.")
            pendientes = [p for p in pendientes if p not in tanda and p not in extras]
        if len(tanda) != n:
            raise ValueError(f"Faltan partidos de {ronda}: hay {len(tanda)} de {n}.")
        equipos = frozenset(e for p in tanda for e in (p.equipo_local, p.equipo_visitante))
        if len(equipos) != 2 * n:
            raise ValueError(f"Un equipo juega dos veces en {ronda}.")
        if ganadores is not None and equipos != ganadores:
            raise ValueError(f"Los equipos de {ronda} no son los ganadores de la ronda anterior.")
        participantes[ronda] = equipos
        nuevos = {_ganador(p, penales) for p in tanda}
        perdedores = set(equipos - nuevos)
        ganadores = nuevos
    if pendientes:
        raise ValueError(f"Sobran {len(pendientes)} partidos despues de la final.")
    if ganadores is None or len(ganadores) != 1:
        raise ValueError("La llave no termina en una final con un solo ganador.")
    a, b = sorted(participantes[rondas[-1]], key=lambda e: e.nombre)
    return RecorridoReal(
        clasificados=participantes[rondas[0]],
        participantes=participantes,
        finalistas=(a, b),
        campeon=next(iter(ganadores)),
    )


_COLUMNAS = ("p_clasifica", "p_octavos", "p_cuartos", "p_semis", "p_final", "p_campeon")


@dataclass(frozen=True)
class EvaluacionTorneo:
    """Que tan bien vio venir el Monte Carlo lo que paso.

    `brier[columna]`: promedio sobre equipos de (p - paso)^2; `brier_referencia` es el
    de predecir a todos la proporcion real (sin distinguir equipos).
    """

    p_campeon_real: float
    puesto_campeon_real: int
    log_loss_campeon: float
    log_loss_campeon_uniforme: float
    p_final_real: float | None
    puesto_final_real: int | None
    brier: Mapping[str, float]
    brier_referencia: Mapping[str, float]
    sin_chance_de_campeon: tuple[Equipo, ...]


def evaluar_torneo(resultado: ResultadoTorneo, real: RecorridoReal) -> EvaluacionTorneo:
    """Compara el resumen del Monte Carlo con el recorrido real (RF-014).

    Raises:
        ValueError: si el campeon real no esta entre los equipos simulados.
    """
    filas = {f.equipo: f for f in resultado.equipos}
    if real.campeon not in filas:
        raise ValueError(f"El campeon real {real.campeon.nombre} no esta en la simulacion.")
    ocurrio = {
        "p_clasifica": real.clasificados,
        "p_octavos": real.participantes.get("octavos", real.clasificados),
        "p_cuartos": real.participantes.get("cuartos", real.clasificados),
        "p_semis": real.participantes.get("semis", real.clasificados),
        "p_final": frozenset(real.finalistas),
        "p_campeon": frozenset({real.campeon}),
    }
    n = len(filas)
    brier: dict[str, float] = {}
    referencia: dict[str, float] = {}
    for columna in _COLUMNAS:
        brier[columna] = (
            sum(
                (float(getattr(f, columna)) - (e in ocurrio[columna])) ** 2
                for e, f in filas.items()
            )
            / n
        )
        q = len(ocurrio[columna] & filas.keys()) / n
        referencia[columna] = q * (1 - q)

    ranking = sorted(filas.values(), key=lambda f: (-f.p_campeon, f.equipo.nombre))
    puesto = next(i for i, f in enumerate(ranking, start=1) if f.equipo == real.campeon)
    p_campeon = filas[real.campeon].p_campeon
    final_real = set(real.finalistas)
    p_final: float | None = None
    puesto_final: int | None = None
    for i, fp in enumerate(resultado.finales_frecuentes, start=1):
        if {fp.equipo_a, fp.equipo_b} == final_real:
            p_final, puesto_final = fp.probabilidad, i
            break
    return EvaluacionTorneo(
        p_campeon_real=p_campeon,
        puesto_campeon_real=puesto,
        log_loss_campeon=-math.log(max(p_campeon, P_MINIMA)),
        log_loss_campeon_uniforme=math.log(n),
        p_final_real=p_final,
        puesto_final_real=puesto_final,
        brier=brier,
        brier_referencia=referencia,
        sin_chance_de_campeon=tuple(
            sorted((e for e, f in filas.items() if f.p_campeon == 0.0), key=lambda e: e.nombre)
        ),
    )
