"""Capa1Predictor (RF-004): matriz, W/D/L, sede y baja confianza."""

import math
from datetime import date

import numpy as np
import pytest

from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    Equipo,
    ParametrosCapa1,
    ParametrosEquipoDC,
    Partido,
    TipoSede,
)
from horizonte_de_gol.domain.interfaces import CapaPredictiva
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import (
    Capa1Predictor,
    goles_esperados,
    wdl_tiempo_extra,
)


def _eq(alpha: float, beta: float, baja: bool = False) -> ParametrosEquipoDC:
    return ParametrosEquipoDC(
        alpha=alpha, beta=beta, baja_confianza=baja, n_partidos=0 if baja else 30
    )


def _parametros(**equipos: ParametrosEquipoDC) -> ParametrosCapa1:
    return ParametrosCapa1(
        equipos={Equipo(n): p for n, p in equipos.items()},
        intercepto=0.1,
        gamma=0.25,
        rho=-0.07,
        por_defecto=_eq(-0.3, -0.3, baja=True),
        fecha_referencia=date(2026, 6, 11),
    )


_PARAMS = _parametros(A=_eq(0.8, 0.6), B=_eq(0.2, 0.1), C=_eq(0.2, 0.1), D=_eq(0.0, 0.0, baja=True))


def _ctx(local: str, visitante: str, sede: TipoSede = TipoSede.NEUTRAL) -> ContextoPrediccion:
    return ContextoPrediccion(
        partido=Partido(Equipo(local), Equipo(visitante), date(2026, 6, 20), sede)
    )


def test_implementa_capa_predictiva_y_exige_parametros() -> None:
    predictor: CapaPredictiva = Capa1Predictor(_PARAMS)
    assert callable(predictor.predecir)
    with pytest.raises(TypeError):
        Capa1Predictor()  # type: ignore[call-arg]


def test_goles_esperados_siguen_la_parametrizacion() -> None:
    lam, mu = goles_esperados(_PARAMS, _ctx("A", "B", TipoSede.LOCAL))
    assert lam == pytest.approx(math.exp(0.1 + 0.8 - 0.1 + 0.25))
    assert mu == pytest.approx(math.exp(0.1 + 0.2 - 0.6))


def test_visitante_le_da_la_ventaja_al_segundo() -> None:
    lam, mu = goles_esperados(_PARAMS, _ctx("A", "B", TipoSede.VISITANTE))
    assert lam == pytest.approx(math.exp(0.1 + 0.8 - 0.1))
    assert mu == pytest.approx(math.exp(0.1 + 0.2 - 0.6 + 0.25))


def test_matriz_y_wdl_consistentes() -> None:
    predictor = Capa1Predictor(_PARAMS)
    matriz = predictor.matriz_goles(_ctx("A", "B"))
    pred = predictor.predecir(_ctx("A", "B"))
    assert matriz.matriz.shape == (9, 9)
    assert matriz.matriz.sum() == pytest.approx(1.0, abs=1e-9)
    assert pred.p_w == pytest.approx(float(np.tril(matriz.matriz, -1).sum()))
    assert pred.p_d == pytest.approx(float(np.trace(matriz.matriz)))
    assert pred.p_w + pred.p_d + pred.p_l == pytest.approx(1.0, abs=1e-9)
    i, j = matriz.marcador_mas_probable
    assert 0 <= i <= 8 and 0 <= j <= 8


def test_equipos_iguales_en_neutral_son_simetricos() -> None:
    pred = Capa1Predictor(_PARAMS).predecir(_ctx("B", "C"))
    assert pred.p_w == pytest.approx(pred.p_l, abs=1e-12)


def test_localia_sube_la_probabilidad_del_local() -> None:
    predictor = Capa1Predictor(_PARAMS)
    neutral = predictor.predecir(_ctx("B", "C"))
    local = predictor.predecir(_ctx("B", "C", TipoSede.LOCAL))
    assert local.p_w > neutral.p_w


def test_equipo_mas_fuerte_es_favorito() -> None:
    pred = Capa1Predictor(_PARAMS).predecir(_ctx("A", "B"))
    assert pred.p_w > pred.p_l


def test_baja_confianza_se_propaga_a_la_matriz() -> None:
    predictor = Capa1Predictor(_PARAMS)
    assert not predictor.matriz_goles(_ctx("A", "B")).baja_confianza
    assert predictor.matriz_goles(_ctx("A", "D")).baja_confianza


def test_equipo_desconocido_usa_por_defecto_con_baja_confianza() -> None:
    predictor = Capa1Predictor(_PARAMS)
    matriz = predictor.matriz_goles(_ctx("A", "Atlantis"))
    assert matriz.baja_confianza
    lam, mu = goles_esperados(_PARAMS, _ctx("A", "Atlantis"))
    assert lam == pytest.approx(math.exp(0.1 + 0.8 + 0.3))
    assert mu == pytest.approx(math.exp(0.1 - 0.3 - 0.6))


class TestParametrosCapa1:
    @pytest.mark.parametrize("rho", [0.6, -0.51, float("nan")])
    def test_rho_fuera_de_rango(self, rho: float) -> None:
        with pytest.raises(ValueError, match="rho"):
            ParametrosCapa1(
                equipos={},
                intercepto=0.0,
                gamma=0.2,
                rho=rho,
                por_defecto=_eq(0, 0, baja=True),
                fecha_referencia=date(2026, 1, 1),
            )

    def test_por_defecto_tiene_que_ser_baja_confianza(self) -> None:
        with pytest.raises(ValueError, match="baja confianza"):
            ParametrosCapa1(
                equipos={},
                intercepto=0.0,
                gamma=0.2,
                rho=0.0,
                por_defecto=_eq(0, 0),
                fecha_referencia=date(2026, 1, 1),
            )

    def test_alpha_no_finito(self) -> None:
        with pytest.raises(ValueError, match="finitos"):
            _eq(float("inf"), 0.0)

    def test_gamma_no_finito(self) -> None:
        with pytest.raises(ValueError, match="gamma"):
            ParametrosCapa1(
                equipos={},
                intercepto=0.0,
                gamma=float("nan"),
                rho=0.0,
                por_defecto=_eq(0, 0, baja=True),
                fecha_referencia=date(2026, 1, 1),
            )

    def test_equipos_inmutables(self) -> None:
        with pytest.raises(TypeError):
            _PARAMS.equipos[Equipo("Z")] = _eq(0, 0)  # type: ignore[index]


class TestTiempoExtra:
    """wdl_tiempo_extra (ADR-009): alargue con tasas escaladas."""

    def test_fraccion_uno_es_el_partido_completo(self) -> None:
        p = Capa1Predictor(_PARAMS).predecir(_ctx("A", "B"))
        assert wdl_tiempo_extra(_PARAMS, _ctx("A", "B"), 1.0) == pytest.approx(
            (p.p_w, p.p_d, p.p_l)
        )

    def test_alargue_tiene_mas_empates(self) -> None:
        _, d_90, _ = wdl_tiempo_extra(_PARAMS, _ctx("A", "B"), 1.0)
        w, d_30, p_l = wdl_tiempo_extra(_PARAMS, _ctx("A", "B"), 1 / 3)
        assert d_30 > d_90
        assert w > p_l
        assert w + d_30 + p_l == pytest.approx(1.0)

    @pytest.mark.parametrize("fraccion", [0.0, -0.1, 1.5])
    def test_fraccion_invalida(self, fraccion: float) -> None:
        with pytest.raises(ValueError, match="fraccion"):
            wdl_tiempo_extra(_PARAMS, _ctx("A", "B"), fraccion)
