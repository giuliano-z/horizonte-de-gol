"""HistorialPartidos - arma el ContextoPrediccion de un partido (RF-005/006/007).

Indexa una vez los partidos jugados por equipo y por cruce, y para cada
partido a predecir devuelve solo lo jugado ANTES de su fecha: los factores no
pueden ver el resultado del partido que predicen ni nada posterior.
"""

from bisect import bisect_left
from collections import defaultdict
from datetime import date

import pandas as pd

from horizonte_de_gol.domain.entities import (
    ConfiguracionCapa2,
    ContextoPrediccion,
    Equipo,
    Partido,
    TipoSede,
)


def _par(a: Equipo, b: Equipo) -> tuple[str, str]:
    return (a.nombre, b.nombre) if a.nombre <= b.nombre else (b.nombre, a.nombre)


class HistorialPartidos:
    """Historial de partidos jugados, consultable por fecha."""

    def __init__(self, jugados: pd.DataFrame, config: ConfiguracionCapa2) -> None:
        """`jugados`: columnas de cargar_partidos_jugados, en orden cronologico."""
        if not jugados["fecha"].is_monotonic_increasing:
            raise ValueError("El historial debe venir en orden cronologico.")
        self._n = max(config.n_forma, 1)
        self._m = config.m_h2h
        self._por_equipo: dict[str, list[Partido]] = defaultdict(list)
        self._por_cruce: dict[tuple[str, str], list[Partido]] = defaultdict(list)
        columnas = [
            "fecha",
            "equipo_local",
            "equipo_visitante",
            "goles_local",
            "goles_visitante",
            "tipo_sede",
        ]
        for fecha, local, visitante, gl, gv, sede in jugados[columnas].itertuples(
            index=False, name=None
        ):
            partido = Partido(
                equipo_local=Equipo(str(local)),
                equipo_visitante=Equipo(str(visitante)),
                fecha=pd.Timestamp(fecha).date(),
                tipo_sede=TipoSede(sede),
                goles_local=int(gl),
                goles_visitante=int(gv),
            )
            self._por_equipo[partido.equipo_local.nombre].append(partido)
            self._por_equipo[partido.equipo_visitante.nombre].append(partido)
            self._por_cruce[_par(partido.equipo_local, partido.equipo_visitante)].append(partido)
        self._fechas_equipo = {k: [p.fecha for p in v] for k, v in self._por_equipo.items()}
        self._fechas_cruce = {k: [p.fecha for p in v] for k, v in self._por_cruce.items()}

    def _previos(
        self, partidos: list[Partido], fechas: list[date], antes_de: date, cuantos: int
    ) -> tuple[Partido, ...]:
        fin = bisect_left(fechas, antes_de)
        return tuple(partidos[max(0, fin - cuantos) : fin])

    def contexto(self, partido: Partido) -> ContextoPrediccion:
        """Contexto con los ultimos partidos de cada equipo y del cruce antes de la fecha."""
        local, visitante = partido.equipo_local.nombre, partido.equipo_visitante.nombre
        cruce = _par(partido.equipo_local, partido.equipo_visitante)
        return ContextoPrediccion(
            partido=partido,
            historico_local=self._previos(
                self._por_equipo.get(local, []),
                self._fechas_equipo.get(local, []),
                partido.fecha,
                self._n,
            ),
            historico_visitante=self._previos(
                self._por_equipo.get(visitante, []),
                self._fechas_equipo.get(visitante, []),
                partido.fecha,
                self._n,
            ),
            historico_h2h=self._previos(
                self._por_cruce.get(cruce, []),
                self._fechas_cruce.get(cruce, []),
                partido.fecha,
                self._m,
            ),
        )
