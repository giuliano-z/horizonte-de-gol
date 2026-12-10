"""Fase de grupos vectorizada (RF-010): sorteo del marcador y tabla."""

import numpy as np
import pytest

from horizonte_de_gol.domain.layers.capa1_dixon_coles._modelo import matriz_marcadores
from horizonte_de_gol.domain.layers.capa3_montecarlo.grupos import (
    PartidoSorteable,
    simular_grupo,
)

_MATRIZ = matriz_marcadores(1.4, 1.1, -0.05)
_CRITERIOS = ("puntos", "diferencia_goles", "goles_a_favor", "sorteo")


def _partido(
    p_wdl: tuple[float, float, float], local: int = 0, visitante: int = 1
) -> PartidoSorteable:
    return PartidoSorteable.desde_matriz(local, visitante, p_wdl, _MATRIZ)


@pytest.mark.parametrize(
    ("p_wdl", "esperado"),
    [((1.0, 0.0, 0.0), "local"), ((0.0, 1.0, 0.0), "empate"), ((0.0, 0.0, 1.0), "visitante")],
)
def test_el_marcador_respeta_el_resultado_sorteado(
    p_wdl: tuple[float, float, float], esperado: str
) -> None:
    gl, gv = _partido(p_wdl).sortear(np.random.default_rng(1), 5_000)
    if esperado == "local":
        assert np.all(gl > gv)
    elif esperado == "empate":
        assert np.all(gl == gv)
    else:
        assert np.all(gl < gv)
    assert int(np.min(gl)) >= 0 and int(np.max(gl)) <= 8


def test_frecuencias_de_resultado_siguen_a_la_prediccion() -> None:
    gl, gv = _partido((0.5, 0.3, 0.2)).sortear(np.random.default_rng(2), 200_000)
    assert np.mean(gl > gv) == pytest.approx(0.5, abs=0.005)
    assert np.mean(gl == gv) == pytest.approx(0.3, abs=0.005)
    assert np.mean(gl < gv) == pytest.approx(0.2, abs=0.005)


def test_marcador_condicional_sigue_a_la_matriz() -> None:
    """Dado empate, P(0-0) es la de la matriz renormalizada a la diagonal."""
    gl, _ = _partido((0.0, 1.0, 0.0)).sortear(np.random.default_rng(3), 200_000)
    esperado = _MATRIZ[0, 0] / np.trace(_MATRIZ)
    assert np.mean(gl == 0) == pytest.approx(esperado, abs=0.005)


def test_resultado_sin_masa_en_la_matriz_falla() -> None:
    solo_empates = np.diag(np.full(9, 1 / 9))
    with pytest.raises(ValueError, match="no tiene masa"):
        PartidoSorteable.desde_matriz(0, 1, (0.5, 0.5, 0.0), solo_empates)
    # Sin masa pero con probabilidad 0: se acepta (nunca se sortea).
    PartidoSorteable.desde_matriz(0, 1, (0.0, 1.0, 0.0), solo_empates)


def test_tabla_con_resultados_fijos() -> None:
    """0 le gana a 1 y a 2; 1 le gana a 2 -> 0 (6 pts), 1 (3), 2 (0)."""
    partidos = [
        _partido((1.0, 0.0, 0.0), 0, 1),
        _partido((1.0, 0.0, 0.0), 0, 2),
        _partido((1.0, 0.0, 0.0), 1, 2),
    ]
    tabla = simular_grupo(3, partidos, _CRITERIOS, np.random.default_rng(4), 1_000)
    assert np.all(tabla.orden == [0, 1, 2])
    assert np.all(tabla.puntos == [6, 3, 0])
    assert np.all(tabla.diferencia_goles.sum(axis=1) == 0)
    assert np.all(tabla.estadistica_en_puesto("puntos", 1) == 3)
    assert np.all(tabla.goles_a_favor >= 0)


def test_empate_en_puntos_se_define_por_diferencia_de_gol() -> None:
    """Tres empates: todos con 2 puntos y DG 0; decide goles a favor o sorteo, nunca puntos."""
    partidos = [
        _partido((0.0, 1.0, 0.0), 0, 1),
        _partido((0.0, 1.0, 0.0), 0, 2),
        _partido((0.0, 1.0, 0.0), 1, 2),
    ]
    tabla = simular_grupo(3, partidos, _CRITERIOS, np.random.default_rng(5), 20_000)
    assert np.all(tabla.puntos == 2)
    gf_primero = tabla.estadistica_en_puesto("goles_a_favor", 0)
    gf_tercero = tabla.estadistica_en_puesto("goles_a_favor", 2)
    assert np.all(gf_primero >= gf_tercero)
    # Por simetria, cada equipo termina primero ~1/3 de las veces.
    primeros = np.bincount(tabla.orden[:, 0], minlength=3) / 20_000
    np.testing.assert_allclose(primeros, 1 / 3, atol=0.02)
