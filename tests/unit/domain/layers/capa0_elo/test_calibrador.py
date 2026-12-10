"""Tests unitarios de la calibracion rolling de d (RF-002).

Dominio puro (ADR-006): los tests construyen DataFrames en memoria, sin archivos.
"""

from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa0
from horizonte_de_gol.domain.layers.capa0_elo import calibrador
from horizonte_de_gol.domain.layers.capa0_elo._formulas import actualizar_elo
from horizonte_de_gol.domain.layers.capa0_elo.calibrador import (
    EMPATE,
    GANA_LOCAL,
    GANA_VISITANTE,
    calibrar_d,
    log_loss_promedio,
    reconstruir_rolling,
)
from horizonte_de_gol.domain.layers.capa0_elo.predictor import predecir

_CONFIG = ConfiguracionCapa0()
_COLUMNAS = ["fecha", "equipo_local", "equipo_visitante", "goles_local", "goles_visitante"]


def _df(filas: list[tuple[date, str, str, int, int, bool]]) -> pd.DataFrame:
    """Filas (fecha, local, visitante, gl, gv, neutral) en el formato de cargar_partidos_jugados."""
    df = pd.DataFrame([f[:5] for f in filas], columns=_COLUMNAS)
    df["tipo_sede"] = ["neutral" if f[5] else "local" for f in filas]
    return df


def _sinteticos(
    n_partidos: int, d_real: float, seed: int = 42, separacion: float = 40.0
) -> pd.DataFrame:
    """Simula partidos con el MISMO proceso que el modelo asume.

    Para cada partido: P(G/E/P) = Davidson(ratings vigentes, d_real), se sortea
    el resultado y los ratings se actualizan con la regla Elo de la config.
    Con suficientes partidos, calibrar_d tiene que recuperar d_real.
    """
    rng = np.random.default_rng(seed)
    equipos = [f"E{i}" for i in range(12)]
    ratings: dict[str, float] = {e: 1500.0 + separacion * i for i, e in enumerate(equipos)}
    filas: list[tuple[date, str, str, int, int, bool]] = []
    inicio = date(2000, 1, 1)
    for i in range(n_partidos):
        local, visitante = rng.choice(equipos, size=2, replace=False)
        neutral = bool(i % 3 == 0)
        ventaja = 0.0 if neutral else _CONFIG.ventaja_local
        pred = predecir(ratings[local], ratings[visitante], ventaja=ventaja, d=d_real)
        u = rng.random()
        if u < pred.p_w:
            gl, gv, score = 2, 0, 1.0
        elif u < pred.p_w + pred.p_d:
            gl, gv, score = 1, 1, 0.5
        else:
            gl, gv, score = 0, 1, 0.0
        filas.append((inicio + timedelta(days=i), str(local), str(visitante), gl, gv, neutral))
        ratings[local], ratings[visitante] = actualizar_elo(
            ratings[local], ratings[visitante], score, _CONFIG.k, ventaja_local=ventaja
        )
    return _df(filas)


class TestReconstruccionRolling:
    def test_rolling_usa_ratings_previos_al_partido(self) -> None:
        """Cada partido se evalua con los ratings vigentes ANTES de jugarse."""
        df = _df(
            [
                (date(2020, 1, 1), "A", "B", 2, 0, True),  # A sube, B baja
                (date(2020, 1, 2), "B", "C", 1, 0, True),  # B arranca < 1500, C = 1500
                (date(2020, 1, 3), "C", "A", 1, 1, True),  # C < 1500 (perdio), A > 1500
            ]
        )
        muestra = reconstruir_rolling(df, _CONFIG)

        assert len(muestra) == 3
        assert muestra.e_local[0] == pytest.approx(0.5)  # 1500 vs 1500 neutral
        assert muestra.e_local[1] < 0.5  # B perdio el partido 1
        assert muestra.e_local[2] < 0.5  # C perdio el 2 y A gano el 1
        assert muestra.resultado.tolist() == [GANA_LOCAL, GANA_LOCAL, EMPATE]

    def test_resultado_codifica_derrota_local(self) -> None:
        muestra = reconstruir_rolling(_df([(date(2020, 1, 1), "A", "B", 0, 3, False)]), _CONFIG)
        assert muestra.resultado.tolist() == [GANA_VISITANTE]

    def test_rolling_aplica_ventaja_local_de_la_config(self) -> None:
        df = _df([(date(2020, 1, 1), "A", "B", 1, 0, False)])
        sin_ventaja = reconstruir_rolling(df, ConfiguracionCapa0(ventaja_local=0.0))
        con_ventaja = reconstruir_rolling(df, _CONFIG)
        assert sin_ventaja.e_local[0] == pytest.approx(0.5)
        assert con_ventaja.e_local[0] > 0.5


class TestCalibrarD:
    def test_calibracion_recupera_d_sintetico(self) -> None:
        """3000 partidos simulados con d=0.30: |d_recuperado - 0.30| < 0.03."""
        resultado = calibrar_d(_sinteticos(3000, 0.30), _CONFIG, date(2030, 1, 1))
        assert resultado.d_calibrado == pytest.approx(0.30, abs=0.03)

    def test_optimo_es_minimo_de_la_curva_de_log_loss(self) -> None:
        """El d calibrado no es peor que ningun punto de una grilla en [0.15, 0.50]."""
        df = _sinteticos(1500, 0.30)
        resultado = calibrar_d(df, _CONFIG, date(2030, 1, 1))
        muestra = reconstruir_rolling(df, _CONFIG)
        for d in np.linspace(0.15, 0.50, 15):
            assert resultado.log_loss_final <= log_loss_promedio(muestra, float(d)) + 1e-9

    def test_solo_usa_partidos_anteriores_a_la_fecha_de_corte(self) -> None:
        df = _sinteticos(1500, 0.30)
        corte = date(2000, 1, 1) + timedelta(days=1000)
        resultado = calibrar_d(df, _CONFIG, corte)
        assert resultado.n_partidos_training == 1000
        assert resultado.fecha_corte == corte

    def test_determinismo_misma_entrada_mismo_d(self) -> None:
        df = _sinteticos(800, 0.30)
        r1 = calibrar_d(df, _CONFIG, date(2030, 1, 1))
        r2 = calibrar_d(df, _CONFIG, date(2030, 1, 1))
        assert r1 == r2

    def test_metadata_incluye_conteo_de_clamps(self) -> None:
        resultado = calibrar_d(_sinteticos(1000, 0.30), _CONFIG, date(2030, 1, 1))
        assert 0 <= resultado.n_partidos_clampeados < resultado.n_partidos_training
        assert resultado.iteraciones > 0
        assert resultado.como_dict()["fecha_corte"] == "2030-01-01"


class TestComportamientoNoDeseado:
    def test_n4_training_vacio_lanza_value_error(self) -> None:
        df = _df([(date(2023, 1, 1), "A", "B", 2, 0, False)])
        with pytest.raises(ValueError, match="Training set vacio"):
            calibrar_d(df, _CONFIG, date(2020, 1, 1))

    def test_n2_d_fuera_de_rango_lanza_runtime_error(self) -> None:
        """Puros empates entre parejos empujan d al techo: RuntimeError, no warning."""
        filas = [(date(2000, 1, 1) + timedelta(days=i), "A", "B", 1, 1, True) for i in range(600)]
        with pytest.raises(RuntimeError, match="fuera del rango esperado"):
            calibrar_d(_df(filas), _CONFIG, date(2030, 1, 1))

    def test_n2_sin_empates_tambien_queda_fuera_de_rango(self) -> None:
        filas = [(date(2000, 1, 1) + timedelta(days=i), "A", "B", 1, 0, True) for i in range(600)]
        with pytest.raises(RuntimeError, match="fuera del rango esperado"):
            calibrar_d(_df(filas), _CONFIG, date(2030, 1, 1))

    def test_n5_optimizador_que_no_converge_lanza_runtime_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """N5: success=False del optimizador se propaga como RuntimeError."""

        def _no_converge(*_args: object, **_kwargs: object) -> SimpleNamespace:
            return SimpleNamespace(x=0.3, fun=1.0, success=False, message="max iter", nfev=500)

        monkeypatch.setattr(calibrador, "minimize_scalar", _no_converge)
        with pytest.raises(RuntimeError, match="no convergio"):
            calibrar_d(_sinteticos(300, 0.30), _CONFIG, date(2030, 1, 1))

    def test_n6_mismatches_extremos_se_cuentan_como_clamps(self) -> None:
        """N6: con diferencias de rating enormes hay clamps y se reportan, sin error."""
        resultado = calibrar_d(_sinteticos(2000, 0.30, separacion=150.0), _CONFIG, date(2030, 1, 1))
        assert resultado.n_partidos_clampeados > 0
        assert resultado.porcentaje_clampeados == pytest.approx(
            resultado.n_partidos_clampeados / resultado.n_partidos_training * 100, abs=0.01
        )
