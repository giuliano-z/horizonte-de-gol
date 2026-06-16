"""Invariante P(W)+P(D)+P(L) == 1.0 (+-0.001), cada componente en [0,1]. RF-002/004/009."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from horizonte_de_gol.domain.entities import PrediccionWDL


@given(
    p_w=st.floats(min_value=0.0, max_value=1.0),
    p_d=st.floats(min_value=0.0, max_value=1.0),
)
def test_prediccion_wdl_acepta_distribuciones_validas(p_w: float, p_d: float) -> None:
    p_l = 1.0 - p_w - p_d
    if not 0.0 <= p_l <= 1.0:
        return  # la combinacion no representa una distribucion valida, se descarta
    PrediccionWDL(p_w=p_w, p_d=p_d, p_l=p_l)  # no debe lanzar


def test_prediccion_wdl_rechaza_suma_invalida() -> None:
    with pytest.raises(ValueError):
        PrediccionWDL(p_w=0.5, p_d=0.4, p_l=0.4)  # suma 1.3


def test_prediccion_wdl_rechaza_componente_fuera_de_rango() -> None:
    with pytest.raises(ValueError):
        PrediccionWDL(p_w=1.2, p_d=-0.1, p_l=-0.1)
