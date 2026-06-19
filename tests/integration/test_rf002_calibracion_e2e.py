"""Tests de integración para RF-002 (calibración E2E con dataset real)."""

from datetime import date
from pathlib import Path

import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa0
from horizonte_de_gol.domain.layers.capa0_elo.calibrador import calibrar
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_historico
from horizonte_de_gol.infrastructure.persistence.ratings_store import cargar_ratings

RUTA_CSV = Path("data/raw/international_results.csv")


@pytest.mark.integration
class TestCalibracionE2E:
    """Tests de integración con el CSV real de Kaggle."""

    def test_calibracion_e2e_pipeline_completo(self, tmp_path: Path) -> None:
        """Pipeline completo RF-001 + RF-002 sobre dataset real.

        Verifica:
        - d ∈ [0.15, 0.50]
        - JSON conserva todos los ratings de RF-001 intactos
        - d_calibrado actualizado
        - porcentaje_clampeados < 10%
        """
        if not RUTA_CSV.exists():
            pytest.skip(f"CSV no encontrado: {RUTA_CSV}")

        # 1. RF-001: estimar ratings
        df = cargar_historico(RUTA_CSV, incluir_sin_resultado=True)
        df_jugados = df.dropna(subset=["goles_local", "goles_visitante"])

        salida_ratings = tmp_path / "ratings.json"
        config = ConfiguracionCapa0()
        est = EstimadorElo(config=config, salida=salida_ratings)
        est.estimar(df_jugados)

        ratings_antes, d_antes = cargar_ratings(salida_ratings)
        assert d_antes == 0.0  # placeholder
        n_equipos_antes = len(ratings_antes)
        assert n_equipos_antes >= 200

        # 2. RF-002: calibrar d
        meta = calibrar(
            path_csv=RUTA_CSV,
            path_ratings=salida_ratings,
            fecha_corte=date(2022, 1, 1),
        )

        # 3. Verificaciones
        assert 0.15 <= meta["d_calibrado"] <= 0.50, (
            f"d={meta['d_calibrado']:.4f} fuera de [0.15, 0.50]"
        )
        assert meta["log_loss_final"] > 0
        assert meta["n_partidos_training"] >= 40_000
        assert meta["n_partidos_clampeados"] >= 0
        assert meta["porcentaje_clampeados"] < 10.0, (
            f"Clamps={meta['porcentaje_clampeados']:.2f}% >= 10%"
        )
        assert meta["iteraciones"] > 0
        assert meta["fecha_corte"] == "2022-01-01"

        # 4. Verificar que JSON preserva ratings
        ratings_despues, d_despues = cargar_ratings(salida_ratings)
        assert d_despues == meta["d_calibrado"]
        assert len(ratings_despues) == n_equipos_antes

        # Verificar que los ratings no cambiaron (solo d)
        for equipo, rating in ratings_antes.items():
            assert ratings_despues[equipo] == pytest.approx(rating, rel=1e-9), (
                f"Rating de {equipo} cambio de {rating} a {ratings_despues[equipo]}"
            )
