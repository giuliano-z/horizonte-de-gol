import pytest

from horizonte_de_gol.domain.layers.capa3_montecarlo.tanda import (
    conversion_suavizada,
    prob_gana_tanda,
)


def test_sin_datos_queda_en_el_promedio() -> None:
    assert conversion_suavizada(0, 0) == pytest.approx(0.75)


def test_con_muchos_datos_manda_el_registro() -> None:
    assert conversion_suavizada(19, 21) == pytest.approx(26.5 / 31)


def test_registro_imposible_falla() -> None:
    with pytest.raises(ValueError):
        conversion_suavizada(3, 2)
    with pytest.raises(ValueError):
        conversion_suavizada(-1, 2)


def test_lados_iguales_es_moneda() -> None:
    assert prob_gana_tanda([0.7] * 5, [0.7] * 5) == pytest.approx(0.5)


def test_simetria() -> None:
    a, b = [0.86, 0.79, 0.75, 0.75, 0.63], [0.75, 0.75, 0.68, 0.65, 0.63]
    assert prob_gana_tanda(a, b) + prob_gana_tanda(b, a) == pytest.approx(1.0)


def test_mejores_pateadores_ganan_mas() -> None:
    assert prob_gana_tanda([0.85] * 5, [0.7] * 5) > 0.5


def test_coincide_con_la_simulacion_del_trofeo() -> None:
    a = [conversion_suavizada(*r) for r in [(19, 21), (2, 2), (3, 4), (2, 5), (0, 0)]]
    b = [conversion_suavizada(*r) for r in [(1, 3), (0, 2), (0, 1), (0, 0), (0, 0)]]
    assert prob_gana_tanda(a, b) == pytest.approx(0.585, abs=0.01)


@pytest.mark.parametrize("lado", [[0.7] * 4, [0.7] * 6, [0.7, 0.7, 0.7, 0.7, 1.0]])
def test_lado_invalido_falla(lado: list[float]) -> None:
    with pytest.raises(ValueError):
        prob_gana_tanda(lado, [0.7] * 5)
