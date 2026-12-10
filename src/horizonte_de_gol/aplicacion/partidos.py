"""Partidos del dataset como entidades del dominio y armado del test set (RF-014)."""

from datetime import date

import pandas as pd

from horizonte_de_gol.domain.entities import Equipo, Partido, TipoSede

ETIQUETAS_NIVEL = {0: "capa0", 1: "capa0+1", 2: "capa0+1+2"}
"""Nombre de cada nivel en los reportes de backtest (ADR-010)."""

_COLUMNAS = (
    "fecha",
    "equipo_local",
    "equipo_visitante",
    "tipo_sede",
    "goles_local",
    "goles_visitante",
)


def partidos_desde_df(df: pd.DataFrame) -> list[Partido]:
    """Partidos jugados (con goles) del DataFrame de `cargar_partidos_jugados`."""
    return [
        Partido(Equipo(str(loc)), Equipo(str(vis)), f, TipoSede(sede), int(gl), int(gv))
        for f, loc, vis, sede, gl, gv in df[list(_COLUMNAS)].itertuples(index=False, name=None)
    ]


def seleccionar_test_set(
    jugados: pd.DataFrame, desde: date, hasta: date | None, competicion: str | None
) -> list[Partido]:
    """Partidos jugados en [desde, hasta), opcionalmente de una sola competicion."""
    filtro = jugados["fecha"] >= desde
    if hasta is not None:
        filtro &= jugados["fecha"] < hasta
    if competicion is not None:
        filtro &= jugados["torneo"] == competicion
    return partidos_desde_df(jugados[filtro])
