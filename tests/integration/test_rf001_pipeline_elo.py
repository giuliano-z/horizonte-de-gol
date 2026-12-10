"""Tests de integración para RF-001 (pipeline Elo completo)."""

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa0
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_historico
from horizonte_de_gol.infrastructure.persistence.ratings_store import (
    cargar_ratings,
    guardar_ratings,
)

RUTA_CSV = Path("data/raw/international_results.csv")


@pytest.mark.integration
class TestPipelineElo:
    """Tests de integración con el CSV real de Kaggle."""

    def test_pipeline_completo_con_csv_kaggle(self, tmp_path: Path) -> None:
        """Carga CSV real, procesa con Elo y verifica sanity checks."""
        assert RUTA_CSV.exists(), f"Falta el dataset versionado (ADR-005): {RUTA_CSV}"

        # 1. Cargar (incluyendo partidos futuros sin resultado)
        df = cargar_historico(RUTA_CSV, incluir_sin_resultado=True)
        assert len(df) >= 49_000, f"Esperados >=49.000 partidos, obtenidos {len(df)}"

        # 2. Filtrar solo partidos jugados (con score) para Elo
        df_jugados = df.dropna(subset=["goles_local", "goles_visitante"])
        assert len(df_jugados) >= 40_000, (
            f"Esperados >=40.000 partidos jugados, obtenidos {len(df_jugados)}"
        )

        # 3. Procesar con interfaz real (estimar -> persistir -> releer, ADR-006)
        salida = tmp_path / "ratings.json"
        config = ConfiguracionCapa0()
        estimados = EstimadorElo(config=config).estimar(df_jugados)
        guardar_ratings(salida, estimados, d_calibrado=None, datos_hasta=date(2026, 6, 11))

        ratings, d = cargar_ratings(salida)
        assert d is None, "Un artefacto recien calculado no tiene d calibrado"
        assert ratings == estimados

        # 4. Verificaciones
        assert len(ratings) >= 200, f"Esperados >=200 equipos, obtenidos {len(ratings)}"

        for equipo, rating in ratings.items():
            assert np.isfinite(rating), f"Rating no finito para {equipo}: {rating}"

        # 5. Sanity check: Brazil debe estar en top 20
        top_20 = sorted(ratings.items(), key=lambda x: -x[1])[:20]
        nombres_top_20 = [eq.nombre for eq, _ in top_20]
        assert "Brazil" in nombres_top_20, (
            f"Brazil deberia estar en top 20. Top 20: {nombres_top_20}"
        )

    def test_dataset_invalido_lanza_error_claro(self, tmp_path: Path) -> None:
        """CSV con columnas faltantes lanza ValueError con mensaje especifico."""
        csv_path = tmp_path / "invalido.csv"
        csv_path.write_text("date,home_team,away_team\n2020-01-01,A,B\n", encoding="utf-8")
        with pytest.raises(ValueError, match="Columnas faltantes"):
            cargar_historico(csv_path)
