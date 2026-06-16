"""ContextoPrediccion - todo lo que una capa necesita para predecir un partido.

RF-005/006/007/008/009.
"""

from dataclasses import dataclass

from horizonte_de_gol.domain.entities.partido import Partido


@dataclass(frozen=True)
class ContextoPrediccion:
    """Contexto auxiliar para predecir un Partido: historico relevante por equipo.

    TODO (F3): definir exactamente que historico necesita cada factor de
    Capa 2 (RF-005: ultimos N partidos, RF-006: H2H, RF-007: fecha del
    partido anterior). Se deja generico para no comprometer la forma final
    con datos incompletos (Axioma 3 GZSM).
    """

    partido: Partido
    historico_local: tuple[Partido, ...] = ()
    historico_visitante: tuple[Partido, ...] = ()
    historico_h2h: tuple[Partido, ...] = ()
