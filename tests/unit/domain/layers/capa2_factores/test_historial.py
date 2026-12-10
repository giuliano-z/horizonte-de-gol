"""HistorialPartidos: el contexto solo ve partidos anteriores a la fecha."""

from datetime import date

import pandas as pd
import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa2, Equipo, Partido, TipoSede
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos


def _df(filas: list[tuple[str, str, str, int, int]]) -> pd.DataFrame:
    return pd.DataFrame(
        [(date.fromisoformat(f), a, b, gl, gv, "neutral") for f, a, b, gl, gv in filas],
        columns=[
            "fecha",
            "equipo_local",
            "equipo_visitante",
            "goles_local",
            "goles_visitante",
            "tipo_sede",
        ],
    )


_HIST = HistorialPartidos(
    _df(
        [
            ("2026-01-01", "A", "B", 1, 0),
            ("2026-02-01", "B", "A", 2, 2),
            ("2026-03-01", "A", "C", 0, 1),
            ("2026-04-01", "C", "B", 3, 1),
            ("2026-05-01", "A", "B", 4, 0),
        ]
    ),
    ConfiguracionCapa2(n_forma=2, m_h2h=10, min_h2h=1),
)


def _partido(fecha: str, local: str = "A", visitante: str = "B") -> Partido:
    return Partido(Equipo(local), Equipo(visitante), date.fromisoformat(fecha), TipoSede.NEUTRAL)


def test_solo_partidos_anteriores_a_la_fecha() -> None:
    ctx = _HIST.contexto(_partido("2026-05-01"))
    assert all(p.fecha < date(2026, 5, 1) for p in ctx.historico_local + ctx.historico_h2h)
    assert [p.fecha.month for p in ctx.historico_h2h] == [1, 2]


def test_ultimos_n_en_orden_cronologico() -> None:
    ctx = _HIST.contexto(_partido("2026-12-01"))
    assert [p.fecha.month for p in ctx.historico_local] == [3, 5]
    assert [p.fecha.month for p in ctx.historico_visitante] == [4, 5]


def test_h2h_no_depende_del_orden_de_los_equipos() -> None:
    assert _HIST.contexto(_partido("2026-12-01", "A", "B")).historico_h2h == (
        _HIST.contexto(_partido("2026-12-01", "B", "A")).historico_h2h
    )


def test_equipo_sin_historial() -> None:
    ctx = _HIST.contexto(_partido("2026-12-01", "Z", "A"))
    assert ctx.historico_local == () and ctx.historico_h2h == ()


def test_desordenado_falla() -> None:
    df = _df([("2026-02-01", "A", "B", 1, 0), ("2026-01-01", "A", "B", 1, 0)])
    with pytest.raises(ValueError, match="cronologico"):
        HistorialPartidos(df, ConfiguracionCapa2())
