"""Pronostico de los partidos de una tanda con el modelo de clubes, nivel 0+1 (RF-023, R2)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    Equipo,
    ParametrosCapa1,
    Partido,
    PrediccionWDL,
    TipoSede,
)
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import (
    Capa1Predictor,
    goles_esperados,
)
from horizonte_de_gol.domain.pronosticos.calendario import Cruce

DECIMALES = 6
"""Lo que se publica. Redondear evita que otra maquina difiera en el ultimo bit (R6)."""


@dataclass(frozen=True)
class Pronostico:
    cruce: Cruce
    prediccion: PrediccionWDL
    """A los 90 minutos, desde el local."""
    goles_local: float
    goles_visitante: float
    marcador: tuple[int, int]
    pocos_datos: tuple[str, ...]
    """Clubes con menos partidos que el minimo (R5)."""


@dataclass(frozen=True)
class TandaPublicada:
    """Lo que quedo escrito en el registro para una tanda."""

    torneo: str
    tanda: str
    publicado: datetime
    pronosticos: tuple[Pronostico, ...]
    no_publicados: tuple[Cruce, ...]
    """Ya tenian resultado al publicar (N9)."""


def pronosticar(
    parametros: ParametrosCapa1, cruces: Sequence[Cruce], fecha: date, sede: TipoSede
) -> tuple[Pronostico, ...]:
    """Un pronostico por cruce, con los numeros redondeados como se publican."""
    predictor = Capa1Predictor(parametros)
    pronosticos = []
    for cruce in cruces:
        local, visitante = Equipo(cruce.local), Equipo(cruce.visitante)
        contexto = ContextoPrediccion(Partido(local, visitante, fecha, sede))
        p = predictor.predecir(contexto)
        lam, mu = goles_esperados(parametros, contexto)
        pronosticos.append(
            Pronostico(
                cruce=cruce,
                prediccion=PrediccionWDL(
                    p_w=round(p.p_w, DECIMALES),
                    p_d=round(p.p_d, DECIMALES),
                    p_l=round(p.p_l, DECIMALES),
                ),
                goles_local=round(lam, DECIMALES),
                goles_visitante=round(mu, DECIMALES),
                marcador=predictor.matriz_goles(contexto).marcador_mas_probable,
                pocos_datos=tuple(
                    e.nombre for e in (local, visitante) if parametros.de(e).baja_confianza
                ),
            )
        )
    return tuple(pronosticos)
