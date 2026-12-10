"""Evaluador de partidos (RF-014): mismo test set para todos los modelos."""

import math
from datetime import date

import pandas as pd
import pytest

from horizonte_de_gol.domain.backtesting.evaluador import (
    ETIQUETA_UNIFORME,
    evaluar,
    resultado_real,
)
from horizonte_de_gol.domain.entities import (
    ConfiguracionCapa2,
    ContextoPrediccion,
    Equipo,
    Partido,
    PrediccionWDL,
    TipoSede,
)
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos


def _partido(gl: int | None, gv: int | None) -> Partido:
    return Partido(Equipo("A"), Equipo("B"), date(2026, 7, 1), TipoSede.NEUTRAL, gl, gv)


class _Fijo:
    def __init__(self, p: PrediccionWDL) -> None:
        self._p = p
        self.vistos: list[ContextoPrediccion] = []

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        self.vistos.append(contexto)
        return self._p


def _contexto(partido: Partido) -> ContextoPrediccion:
    return ContextoPrediccion(partido=partido)


def test_resultado_real() -> None:
    assert resultado_real(_partido(2, 1)) == "W"
    assert resultado_real(_partido(1, 1)) == "D"
    assert resultado_real(_partido(0, 3)) == "L"
    with pytest.raises(ValueError, match="no tiene resultado"):
        resultado_real(_partido(None, None))


def test_todos_los_modelos_evaluan_los_mismos_partidos() -> None:
    partidos = [_partido(2, 0), _partido(1, 1), _partido(0, 1), _partido(3, 2)]
    bueno = _Fijo(PrediccionWDL(p_w=0.6, p_d=0.25, p_l=0.15))
    malo = _Fijo(PrediccionWDL(p_w=0.1, p_d=0.2, p_l=0.7))
    reporte = evaluar(partidos, {"bueno": bueno, "malo": malo}, _contexto)
    assert reporte.n_partidos == 4
    assert reporte.frecuencia_real == {"W": 0.5, "D": 0.25, "L": 0.25}
    assert [m.etiqueta for m in reporte.modelos] == [ETIQUETA_UNIFORME, "bueno", "malo"]
    assert len(bueno.vistos) == len(malo.vistos) == 4
    assert reporte.de(ETIQUETA_UNIFORME).log_loss == pytest.approx(math.log(3))
    assert reporte.de(ETIQUETA_UNIFORME).accuracy is None
    assert reporte.de("bueno").log_loss < reporte.de("malo").log_loss
    assert reporte.de("bueno").accuracy == 0.5
    with pytest.raises(KeyError):
        reporte.de("otro")


def test_errores() -> None:
    fijo = _Fijo(PrediccionWDL(p_w=0.5, p_d=0.3, p_l=0.2))
    with pytest.raises(ValueError, match="vacio"):
        evaluar([], {"m": fijo}, _contexto)
    with pytest.raises(ValueError, match="No hay modelos"):
        evaluar([_partido(1, 0)], {}, _contexto)
    with pytest.raises(ValueError, match="reservada"):
        evaluar([_partido(1, 0)], {ETIQUETA_UNIFORME: fijo}, _contexto)
    with pytest.raises(ValueError, match="no tiene resultado"):
        evaluar([_partido(None, None)], {"m": fijo}, _contexto)


def test_con_historial_real_cada_partido_ve_solo_su_pasado() -> None:
    """R4: el test set se predice con contextos que no incluyen el propio partido ni posteriores."""
    filas = [
        (date(2026, 6, d), "A", "B", gl, gv, "neutral")
        for d, gl, gv in ((1, 1, 0), (5, 2, 2), (9, 0, 1), (13, 3, 1))
    ]
    df = pd.DataFrame(
        filas,
        columns=[
            "fecha",
            "equipo_local",
            "equipo_visitante",
            "goles_local",
            "goles_visitante",
            "tipo_sede",
        ],
    )
    historial = HistorialPartidos(df, ConfiguracionCapa2())
    partidos = [
        Partido(Equipo("A"), Equipo("B"), f, TipoSede.NEUTRAL, gl, gv)
        for f, _, _, gl, gv, _ in filas[2:]
    ]
    espia = _Fijo(PrediccionWDL(p_w=0.4, p_d=0.3, p_l=0.3))
    evaluar(partidos, {"m": espia}, historial.contexto)
    for contexto in espia.vistos:
        fechas = [p.fecha for p in (*contexto.historico_local, *contexto.historico_h2h)]
        assert fechas and max(fechas) < contexto.partido.fecha
