"""SimuladorTorneo (RF-010/011/012, ADR-009): invariantes, reproducibilidad y errores."""

import math
from dataclasses import replace

import numpy as np
import pytest

from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    CriterioClasificacion,
    Equipo,
    Partido,
    ResultadoTorneo,
    TipoSede,
)
from horizonte_de_gol.domain.interfaces import SimuladorTorneo as ProtocoloSimulador
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import wdl_tiempo_extra
from horizonte_de_gol.domain.layers.capa3_montecarlo.simulador import SimuladorTorneo

from .conftest import (
    INICIO,
    PredictorFuerza,
    contexto,
    parametros_dc,
    torneo_chico,
    torneo_con_terceros,
)

_FUERZA = {"A1": 1.0, "A2": 0.3, "A3": -0.5, "B1": 0.8, "B2": 0.0, "B3": -1.0}


def _simulador(torneo=None, predictor=None) -> SimuladorTorneo:  # type: ignore[no-untyped-def]
    return SimuladorTorneo(
        torneo or torneo_chico(),
        predictor or PredictorFuerza(_FUERZA),
        parametros_dc(),
        contexto,
    )


def _por_nombre(resultado: ResultadoTorneo) -> dict[str, object]:
    return {f.equipo.nombre: f for f in resultado.equipos}


def test_cumple_el_protocolo() -> None:
    simulador: ProtocoloSimulador = _simulador()
    assert simulador.simular(10, 1).n_simulaciones == 10


def test_mismo_seed_mismo_resultado_y_otro_seed_cambia() -> None:
    """RNF-003."""
    a = _simulador().simular(5_000, 42)
    b = _simulador().simular(5_000, 42)
    c = _simulador().simular(5_000, 43)
    assert a == b
    assert a != c


def test_invariantes_de_probabilidad() -> None:
    resultado = _simulador().simular(20_000, 42)
    filas = resultado.equipos
    assert len(filas) == 6
    assert sum(f.p_campeon for f in filas) == pytest.approx(1.0)
    assert sum(f.p_final for f in filas) == pytest.approx(2.0)
    assert sum(f.p_semis for f in filas) == pytest.approx(4.0)
    for f in filas:
        assert sum(f.p_posicion) == pytest.approx(1.0)
        # En este formato clasifican 1ro y 2do de cada grupo.
        assert f.p_clasifica == pytest.approx(f.p_posicion[0] + f.p_posicion[1])
        # Rondas que no se juegan (octavos, cuartos) = clasificar.
        assert f.p_octavos == f.p_cuartos == f.p_clasifica == f.p_semis
        assert f.p_mejor_tercero == 0.0
    for letra in "AB":
        del_grupo = [f for f in filas if f.grupo == letra]
        for puesto in range(3):
            assert sum(f.p_posicion[puesto] for f in del_grupo) == pytest.approx(1.0)


def test_ordenado_por_p_campeon_y_el_mas_fuerte_arriba() -> None:
    resultado = _simulador().simular(20_000, 42)
    campeones = [f.p_campeon for f in resultado.equipos]
    assert campeones == sorted(campeones, reverse=True)
    assert resultado.equipos[0].equipo == Equipo("A1")
    assert (
        resultado.finales_frecuentes[0].probabilidad
        >= resultado.finales_frecuentes[-1].probabilidad
    )
    assert sum(fp.probabilidad for fp in resultado.finales_frecuentes) <= 1.0 + 1e-9


def test_equipo_imbatible_sale_campeon_siempre() -> None:
    fuerza = {**_FUERZA, "B2": math.inf}
    resultado = _simulador(predictor=PredictorFuerza(fuerza)).simular(2_000, 3)
    filas = _por_nombre(resultado)
    assert filas["B2"].p_campeon == 1.0  # type: ignore[attr-defined]
    assert filas["B2"].p_posicion[0] == 1.0  # type: ignore[attr-defined]


def test_anfitrion_juega_de_local_en_la_llave() -> None:
    """Con pais_sede, el anfitrion usa la probabilidad de local (ADR-009)."""
    torneo = torneo_chico(pais_sede="A3")
    fuerza = {n: 0.0 for n in _FUERZA}
    resultado = _simulador(torneo, PredictorFuerza(fuerza, ventaja_local=True)).simular(5_000, 1)
    a3 = _por_nombre(resultado)["A3"]
    assert a3.p_campeon == pytest.approx(a3.p_clasifica)  # type: ignore[attr-defined]
    assert a3.p_clasifica > 0.3  # type: ignore[attr-defined]


def test_todos_los_partidos_se_evaluan_al_inicio_del_torneo() -> None:
    predictor = PredictorFuerza(_FUERZA)
    _simulador(predictor=predictor)
    assert predictor.fechas
    assert set(predictor.fechas) == {INICIO}


def test_mejores_terceros_ocupan_sus_cupos() -> None:
    resultado = _simulador(torneo_con_terceros(), PredictorFuerza({})).simular(20_000, 5)
    filas = resultado.equipos
    assert sum(f.p_mejor_tercero for f in filas) == pytest.approx(2.0)
    assert sum(f.p_clasifica for f in filas) == pytest.approx(8.0)
    assert sum(f.p_campeon for f in filas) == pytest.approx(1.0)
    for f in filas:
        assert f.p_clasifica == pytest.approx(f.p_posicion[0] + f.p_posicion[1] + f.p_mejor_tercero)
        assert f.p_mejor_tercero <= f.p_posicion[2] + 1e-12


def test_criterio_tarjetas_no_se_puede_simular() -> None:
    torneo = torneo_chico(criterios_grupo=("puntos", "tarjetas", "sorteo"))
    with pytest.raises(ValueError, match="tarjetas"):
        _simulador(torneo)
    con_tarjetas = replace(
        torneo_chico(),
        criterio=CriterioClasificacion(primeros=2, segundos=2, mejores_terceros=0),
    )
    with pytest.raises(ValueError, match="tarjetas"):
        _simulador(con_tarjetas)


def test_n_simulaciones_invalido() -> None:
    with pytest.raises(ValueError, match="n_simulaciones"):
        _simulador().simular(0, 42)


def test_probabilidades_de_cruce_son_complementarias() -> None:
    p = _simulador().probabilidades_cruce.neutral
    np.testing.assert_allclose(p + p.T, 1.0)


def test_p_elimina_sigue_la_formula_r6() -> None:
    """R6: P(G) + P(E) * (P(G alargue) + P(E alargue) / 2), alargue DC con tasas a 1/3."""
    predictor = PredictorFuerza(_FUERZA)
    simulador = _simulador(predictor=predictor)
    a1, b2 = Equipo("A1"), Equipo("B2")
    contexto_partido = ContextoPrediccion(partido=Partido(a1, b2, INICIO, TipoSede.NEUTRAL))
    p = predictor.predecir(contexto_partido)
    w, d, _ = wdl_tiempo_extra(parametros_dc(), contexto_partido, 1 / 3)
    equipos = list(torneo_chico().equipos)
    i, j = equipos.index(a1), equipos.index(b2)
    assert simulador.probabilidades_cruce.neutral[i, j] == pytest.approx(
        p.p_w + p.p_d * (w + d / 2)
    )
