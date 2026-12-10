"""Helpers para armar torneos chicos y un modelo de juguete para el Monte Carlo."""

import math
from collections.abc import Mapping
from datetime import date
from itertools import combinations

from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    CriterioClasificacion,
    CruceEliminatorio,
    DefinicionTorneo,
    Equipo,
    ParametrosCapa1,
    ParametrosEquipoDC,
    Partido,
    PrediccionWDL,
    TipoSede,
)

INICIO = date(2026, 6, 11)
CRITERIOS = ("puntos", "diferencia_goles", "goles_a_favor", "sorteo")


class PredictorFuerza:
    """CapaPredictiva de juguete: G/E/P a partir de una fuerza por equipo.

    Si `ventaja_local` es True, un local (TipoSede.LOCAL) gana siempre.
    """

    def __init__(self, fuerza: Mapping[str, float], ventaja_local: bool = False) -> None:
        self._fuerza = fuerza
        self._ventaja_local = ventaja_local
        self.fechas: list[date] = []

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        partido = contexto.partido
        self.fechas.append(partido.fecha)
        if self._ventaja_local and partido.tipo_sede is TipoSede.LOCAL:
            return PrediccionWDL(p_w=1.0, p_d=0.0, p_l=0.0)
        diferencia = self._fuerza.get(partido.equipo_local.nombre, 0.0) - self._fuerza.get(
            partido.equipo_visitante.nombre, 0.0
        )
        if math.isinf(diferencia):
            return PrediccionWDL(p_w=float(diferencia > 0), p_d=0.0, p_l=float(diferencia < 0))
        sesgo = 0.35 * math.tanh(diferencia)
        return PrediccionWDL(p_w=0.375 + sesgo, p_d=0.25, p_l=0.375 - sesgo)


def parametros_dc() -> ParametrosCapa1:
    """Dixon-Coles plano: todos los equipos usan los parametros por defecto."""
    return ParametrosCapa1(
        equipos={},
        intercepto=0.2,
        gamma=0.25,
        rho=-0.05,
        por_defecto=ParametrosEquipoDC(alpha=0.0, beta=0.0, baja_confianza=True, n_partidos=0),
        fecha_referencia=INICIO,
    )


def contexto(partido: Partido) -> ContextoPrediccion:
    return ContextoPrediccion(partido=partido)


def partidos_todos_contra_todos(grupos: Mapping[str, tuple[Equipo, ...]]) -> tuple[Partido, ...]:
    return tuple(
        Partido(a, b, date(2026, 6, 12 + k), TipoSede.NEUTRAL)
        for equipos in grupos.values()
        for k, (a, b) in enumerate(combinations(equipos, 2))
    )


def torneo_chico(
    criterios_grupo: tuple[str, ...] = CRITERIOS, pais_sede: str | None = None
) -> DefinicionTorneo:
    """2 grupos de 3 (A1..A3, B1..B3): semis 1A-2B y 1B-2A, final."""
    grupos = {g: tuple(Equipo(f"{g}{i}") for i in range(1, 4)) for g in "AB"}
    return DefinicionTorneo(
        nombre="Chico",
        competicion="Copa Chica",
        fecha_inicio=INICIO,
        grupos=grupos,
        partidos_grupo=partidos_todos_contra_todos(grupos),
        criterio=CriterioClasificacion(
            primeros=2, segundos=2, mejores_terceros=0, criterios_desempate=CRITERIOS
        ),
        criterios_grupo=criterios_grupo,
        llave=(
            CruceEliminatorio(1, "semis", "1A", "2B", pais_sede),
            CruceEliminatorio(2, "semis", "1B", "2A", pais_sede),
            CruceEliminatorio(3, "final", "W1", "W2", pais_sede),
        ),
    )


def torneo_con_terceros() -> DefinicionTorneo:
    """3 grupos de 3 + 1 mejor tercero: cuartos con 1ros, 2dos y un tercero."""
    grupos = {g: tuple(Equipo(f"{g}{i}") for i in range(1, 4)) for g in "ABC"}
    return DefinicionTorneo(
        nombre="Con terceros",
        competicion="Copa Chica",
        fecha_inicio=INICIO,
        grupos=grupos,
        partidos_grupo=partidos_todos_contra_todos(grupos),
        criterio=CriterioClasificacion(
            primeros=3, segundos=3, mejores_terceros=2, criterios_desempate=CRITERIOS
        ),
        criterios_grupo=CRITERIOS,
        llave=(
            CruceEliminatorio(1, "cuartos", "1A", "3BC"),
            CruceEliminatorio(2, "cuartos", "1B", "3AC"),
            CruceEliminatorio(3, "cuartos", "1C", "2A"),
            CruceEliminatorio(4, "cuartos", "2B", "2C"),
            CruceEliminatorio(5, "semis", "W1", "W2"),
            CruceEliminatorio(6, "semis", "W3", "W4"),
            CruceEliminatorio(7, "final", "W5", "W6"),
        ),
    )
