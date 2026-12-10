"""Tests de integracion para RF-002 (calibracion E2E con el dataset real)."""

from datetime import date
from pathlib import Path

import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa0
from horizonte_de_gol.domain.layers.capa0_elo.calibrador import calibrar_d
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError
from horizonte_de_gol.infrastructure.persistence.ratings_store import (
    cargar_parametros_capa0,
    cargar_ratings,
    guardar_calibracion,
    guardar_ratings,
)

RUTA_CSV = Path("data/raw/international_results.csv")


@pytest.mark.integration
class TestCalibracionE2E:
    """Pipeline RF-001 + RF-002 sobre el CSV real versionado (ADR-005)."""

    def test_calibracion_e2e_pipeline_completo(self, tmp_path: Path) -> None:
        """d en [0.15, 0.50], ratings intactos, clamps < 10 %, y recien ahi se puede predecir."""
        assert RUTA_CSV.exists(), f"Falta el dataset versionado: {RUTA_CSV}"
        config = ConfiguracionCapa0()
        df = cargar_partidos_jugados(RUTA_CSV)

        # 1. RF-001: estimar y persistir sin d
        salida = tmp_path / "ratings.json"
        ratings = EstimadorElo(config).estimar(df)
        guardar_ratings(salida, ratings, d_calibrado=None, datos_hasta=date(2026, 6, 11))
        assert len(ratings) >= 200

        # N1: sin d calibrado no hay parametros para predecir
        with pytest.raises(ArtefactoNoDisponibleError, match="elo calibrar"):
            cargar_parametros_capa0(salida, config)

        # 2. RF-002: calibrar d
        resultado = calibrar_d(df, config, date(2022, 1, 1))
        guardar_calibracion(salida, resultado)

        assert 0.15 <= resultado.d_calibrado <= 0.50
        assert resultado.log_loss_final > 0
        assert resultado.n_partidos_training >= 40_000
        assert resultado.porcentaje_clampeados < 10.0
        assert resultado.iteraciones > 0

        # 3. El artefacto conserva los ratings y ahora tiene d
        ratings_despues, d_despues = cargar_ratings(salida)
        assert d_despues == resultado.d_calibrado
        assert ratings_despues == pytest.approx(ratings, rel=1e-12)
        parametros = cargar_parametros_capa0(salida, config)
        assert parametros.d == resultado.d_calibrado
