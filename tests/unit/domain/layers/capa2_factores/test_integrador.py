"""IntegradorCapa2 (RF-009): logits con el empate de referencia, softmax y desglose."""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from horizonte_de_gol.domain.entities import ContextoPrediccion, DeltaLogit, PrediccionWDL
from horizonte_de_gol.domain.layers.capa2_factores.integrador import IntegradorCapa2, integrar

from .conftest import contexto

_BASE = PrediccionWDL(p_w=0.5, p_d=0.25, p_l=0.25)


def _d(nombre: str, dw: float, dl: float, aplicado: bool = True) -> DeltaLogit:
    return DeltaLogit(nombre_factor=nombre, delta_w=dw, delta_l=dl, aplicado=aplicado)


def test_criterio_srs_un_factor_sube_p_w() -> None:
    final = integrar(_BASE, [_d("forma", 0.3, 0.0)])
    assert final.p_w > _BASE.p_w
    assert final.p_w + final.p_d + final.p_l == pytest.approx(1.0, abs=1e-12)


def test_formula_exacta_del_softmax() -> None:
    final = integrar(_BASE, [_d("forma", 0.3, -0.1)])
    e_w, e_l = 2.0 * math.exp(0.3), 1.0 * math.exp(-0.1)
    assert final.p_w == pytest.approx(e_w / (e_w + 1 + e_l))
    assert final.p_d == pytest.approx(1 / (e_w + 1 + e_l))


def test_sin_factores_devuelve_la_base_exacta() -> None:
    final = integrar(_BASE, [])
    assert (final.p_w, final.p_d, final.p_l) == (0.5, 0.25, 0.25)


def test_deltas_en_cero_devuelven_la_base_exacta() -> None:
    final = integrar(_BASE, [_d("forma", 0.0, 0.0), _d("h2h", 0.0, 0.0)])
    assert (final.p_w, final.p_d, final.p_l) == (0.5, 0.25, 0.25)


def test_factor_no_aplicado_no_cambia_nada_pero_aparece_en_el_desglose() -> None:
    final = integrar(_BASE, [_d("plantel", 5.0, 5.0, aplicado=False)])
    assert (final.p_w, final.p_d, final.p_l) == (0.5, 0.25, 0.25)
    assert not final.desglose["plantel"].delta.aplicado
    assert final.desglose["plantel"].cambio_p_w == 0.0


def test_desglose_muestra_delta_y_cambio_de_cada_factor() -> None:
    final = integrar(_BASE, [_d("forma", 0.3, 0.0), _d("h2h", 0.0, 0.2)])
    forma = final.desglose["forma"]
    assert forma.delta.delta_w == 0.3
    solo_forma = integrar(_BASE, [_d("forma", 0.3, 0.0)])
    assert forma.cambio_p_w == pytest.approx(solo_forma.p_w - 0.5)
    assert final.desglose["h2h"].cambio_p_l > 0


def test_probabilidad_cero_en_la_base_sigue_en_cero() -> None:
    base = PrediccionWDL(p_w=0.0, p_d=0.4, p_l=0.6)
    final = integrar(base, [_d("forma", 2.0, -1.0)])
    assert final.p_w == 0.0
    assert final.p_d + final.p_l == pytest.approx(1.0)


def test_empate_cero_en_la_base_falla_explicito() -> None:
    with pytest.raises(ValueError, match="P_base"):
        integrar(PrediccionWDL(p_w=0.6, p_d=0.0, p_l=0.4), [_d("forma", 0.1, 0.0)])


@settings(max_examples=80, deadline=None)
@given(
    p_w=st.floats(0.01, 0.9),
    p_d_frac=st.floats(0.05, 0.95),
    deltas=st.lists(st.tuples(st.floats(-3, 3), st.floats(-3, 3)), max_size=4),
)
def test_property_suma_uno(p_w: float, p_d_frac: float, deltas: list[tuple[float, float]]) -> None:
    p_d = (1 - p_w) * p_d_frac
    base = PrediccionWDL(p_w=p_w, p_d=p_d, p_l=1 - p_w - p_d)
    final = integrar(base, [_d(f"f{i}", dw, dl) for i, (dw, dl) in enumerate(deltas)])
    assert final.p_w + final.p_d + final.p_l == pytest.approx(1.0, abs=1e-9)


class _BaseFija:
    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        return _BASE


class _FactorFijo:
    nombre = "fijo"

    def valor(self, contexto: ContextoPrediccion) -> float | None:
        return 1.0

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        return _d("fijo", 0.3, -0.3)


def test_integrador_decora_la_base() -> None:
    integrador = IntegradorCapa2(_BaseFija(), [_FactorFijo()])
    final = integrador.predecir(contexto())
    assert final.p_w > 0.5 and final.p_l < 0.25
    assert list(final.desglose) == ["fijo"]


def test_factor_repetido_falla() -> None:
    with pytest.raises(ValueError, match="repetidos"):
        integrar(_BASE, [_d("forma", 0.1, 0.0), _d("forma", 0.2, 0.0)])
