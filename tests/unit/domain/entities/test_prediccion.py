"""Invariante P(W)+P(D)+P(L) == 1.0 (+-0.001), cada componente en [0,1]. RF-002/004/009."""

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from horizonte_de_gol.domain.entities import MatrizGoles, PrediccionWDL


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


def _matriz_con(celdas: dict[tuple[int, int], float]) -> MatrizGoles:
    m = np.zeros((9, 9))
    for (i, j), p in celdas.items():
        m[i, j] = p
    return MatrizGoles(matriz=m)


def test_marcadores_mas_probables_ordena_por_probabilidad() -> None:
    matriz = _matriz_con({(1, 0): 0.5, (0, 0): 0.3, (2, 1): 0.2})
    assert matriz.marcadores_mas_probables(2) == ((1, 0, 0.5), (0, 0, 0.3))


def test_marcadores_mas_probables_desempata_de_forma_determinista() -> None:
    matriz = _matriz_con({(1, 1): 0.25, (0, 1): 0.25, (1, 0): 0.25, (2, 2): 0.25})
    assert [(i, j) for i, j, _ in matriz.marcadores_mas_probables(4)] == [
        (0, 1),
        (1, 0),
        (1, 1),
        (2, 2),
    ]


@pytest.mark.parametrize("k", [0, 82])
def test_marcadores_mas_probables_rechaza_k_fuera_de_rango(k: int) -> None:
    with pytest.raises(ValueError):
        _matriz_con({(0, 0): 1.0}).marcadores_mas_probables(k)
