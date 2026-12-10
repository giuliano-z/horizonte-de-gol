"""Helpers para armar partidos y contextos de Capa 2."""

from datetime import date, timedelta

from horizonte_de_gol.domain.entities import ContextoPrediccion, Equipo, Partido, TipoSede

DIA = date(2026, 6, 20)


def jugado(local: str, visitante: str, gl: int, gv: int, dias_antes: int) -> Partido:
    return Partido(
        Equipo(local), Equipo(visitante), DIA - timedelta(days=dias_antes), TipoSede.NEUTRAL, gl, gv
    )


def contexto(
    local: str = "A",
    visitante: str = "B",
    historico_local: tuple[Partido, ...] = (),
    historico_visitante: tuple[Partido, ...] = (),
    historico_h2h: tuple[Partido, ...] = (),
) -> ContextoPrediccion:
    return ContextoPrediccion(
        partido=Partido(Equipo(local), Equipo(visitante), DIA, TipoSede.NEUTRAL),
        historico_local=historico_local,
        historico_visitante=historico_visitante,
        historico_h2h=historico_h2h,
    )
