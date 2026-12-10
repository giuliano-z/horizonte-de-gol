"""Evaluador de partidos (RF-014): mismo test set para todos los modelos."""

import math
from datetime import date

import pytest

from horizonte_de_gol.domain.backtesting.evaluador import (
    ETIQUETA_UNIFORME,
    evaluar,
    resultado_real,
)
from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    Equipo,
    Partido,
    PrediccionWDL,
    TipoSede,
)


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
