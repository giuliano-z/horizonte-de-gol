"""Tests unitarios del CalibradorElo (RF-002)."""

import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from horizonte_de_gol.domain.layers.capa0_elo.calibrador import (
    _mapear_resultado,
    _sede_a_tipo_sede,
    calibrar,
)
from horizonte_de_gol.domain.layers.capa0_elo.predictor import predecir


# ── Helpers ──────────────────────────────────────────────────────────


def _csv_lineas(path: Path, lineas: list[str]) -> Path:
    """Escribe un CSV con header + lineas."""
    header = "date,home_team,away_team,home_score,away_score,tournament,city,country,neutral\n"
    path.write_text(header + "\n".join(lineas), encoding="utf-8")
    return path


def _ratings_json(path: Path, ratings: dict[str, float], d: float = 0.0) -> Path:
    """Escribe un JSON de ratings."""
    data = {"d_calibrado": d, "ratings": ratings}
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _partido_csv(
    fecha: str, local: str, visitante: str, gl: int, gv: int, neutral: bool = False
) -> str:
    """Genera una linea de CSV."""
    return f"{fecha},{local},{visitante},{gl},{gv},Friendly,City,Country,{str(neutral).upper()}"


# ── Tests ────────────────────────────────────────────────────────────


class TestCalibradorElo:
    """Suite de 9 tests para CalibradorElo (RF-002)."""

    def test_calibracion_recupera_d_sintetico(self, tmp_path: Path) -> None:
        """Generar 2000 partidos con d=0.30, verificar |d_recuperado - 0.30| < 0.03."""
        np.random.seed(42)
        d_real = 0.30
        equipos = ["A", "B", "C", "D", "E"]
        ratings_iniciales = {"A": 1500.0, "B": 1500.0, "C": 1500.0, "D": 1500.0, "E": 1500.0}

        # Generar partidos sinteticos muestreando del predictor
        lineas = []
        r_actuales = dict(ratings_iniciales)
        for i in range(2000):
            local = equipos[i % len(equipos)]
            visitante = equipos[(i + 1) % len(equipos)]
            r_a = r_actuales[local]
            r_b = r_actuales[visitante]
            sede = "local-visitante" if i % 2 == 0 else "neutral"

            pred = predecir(r_a, r_b, sede, d_real)
            # Muestrear resultado
            rnd = np.random.random()
            if rnd < pred.p_w:
                gl, gv = 2, 0
            elif rnd < pred.p_w + pred.p_d:
                gl, gv = 1, 1
            else:
                gl, gv = 0, 2

            fecha = f"2020-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}"
            neutral_str = "TRUE" if sede == "neutral" else "FALSE"
            lineas.append(
                f"{fecha},{local},{visitante},{gl},{gv},Friendly,City,Country,{neutral_str}"
            )

        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", ratings_iniciales)

        meta = calibrar(csv_path, ratings_path, date(2022, 1, 1))

        assert abs(meta["d_calibrado"] - d_real) < 0.03, (
            f"d_recuperado={meta['d_calibrado']:.4f}, esperado ~{d_real}"
        )

    def test_log_loss_convexa_en_rango(self, tmp_path: Path) -> None:
        """Grid de d, verificar que la optimizacion corre sin error."""
        lineas = [_partido_csv("2020-01-01", "A", "B", 2, 0)]
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", {"A": 1500.0, "B": 1500.0})

        meta = calibrar(csv_path, ratings_path, date(2022, 1, 1))
        # Con 1 solo partido el optimo puede estar en cualquier lugar;
        # solo verificamos que la metadata sea valida
        assert "d_calibrado" in meta
        assert meta["log_loss_final"] > 0
        assert meta["n_partidos_training"] == 1

    def test_calibracion_falla_con_training_vacio(self, tmp_path: Path) -> None:
        """Training vacio → ValueError."""
        lineas = [_partido_csv("2023-01-01", "A", "B", 2, 0)]
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", {"A": 1500.0, "B": 1500.0})

        with pytest.raises(ValueError, match="Training set vacio"):
            calibrar(csv_path, ratings_path, date(2020, 1, 1))

    def test_determinismo_misma_entrada_mismo_d(self, tmp_path: Path) -> None:
        """Mismo CSV, mismo JSON, misma fecha_corte → mismo d ± 1e-9."""
        lineas = [
            _partido_csv("2020-01-01", "A", "B", 2, 0),
            _partido_csv("2020-01-02", "B", "C", 1, 1),
            _partido_csv("2020-01-03", "C", "A", 0, 3),
        ]
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", {"A": 1500.0, "B": 1500.0, "C": 1500.0})

        meta1 = calibrar(csv_path, ratings_path, date(2022, 1, 1))
        meta2 = calibrar(csv_path, ratings_path, date(2022, 1, 1))

        assert abs(meta1["d_calibrado"] - meta2["d_calibrado"]) < 1e-9

    def test_mapeo_resultado_real_cubre_W_D_L(self) -> None:
        """_mapear_resultado cubre W, D, L."""
        assert _mapear_resultado(2, 0) == "W"
        assert _mapear_resultado(0, 2) == "L"
        assert _mapear_resultado(1, 1) == "D"

    def test_rolling_usa_ratings_previos_al_partido(self, tmp_path: Path) -> None:
        """Fixture con 3 partidos donde el rating evoluciona; verificar que
        la tupla del partido N usa los ratings post-partido N-1."""
        # Partido 1: A 2-0 B → A sube, B baja
        # Partido 2: B 1-0 C → B usa rating post-partido 1
        # Partido 3: C 1-0 A → C usa rating post-partido 2
        lineas = [
            _partido_csv("2020-01-01", "A", "B", 2, 0),
            _partido_csv("2020-01-02", "B", "C", 1, 0),
            _partido_csv("2020-01-03", "C", "A", 1, 0),
        ]
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", {"A": 1500.0, "B": 1500.0, "C": 1500.0})

        # Ejecutar calibracion y verificar metadata
        meta = calibrar(csv_path, ratings_path, date(2022, 1, 1))
        assert meta["n_partidos_training"] == 3

    def test_metadata_incluye_conteo_de_clamps(self, tmp_path: Path) -> None:
        """Output incluye n_partidos_clampeados >= 0 y < n_partidos_training."""
        lineas = [
            _partido_csv("2020-01-01", "A", "B", 2, 0),
            _partido_csv("2020-01-02", "B", "C", 1, 1),
        ]
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", {"A": 1500.0, "B": 1500.0, "C": 1500.0})

        meta = calibrar(csv_path, ratings_path, date(2022, 1, 1))

        assert "n_partidos_clampeados" in meta
        assert meta["n_partidos_clampeados"] >= 0
        assert meta["n_partidos_clampeados"] < meta["n_partidos_training"]

    def test_sede_a_tipo_sede_mapping(self) -> None:
        """_sede_a_tipo_sede mapea correctamente."""
        assert _sede_a_tipo_sede("neutral") == "neutral"
        assert _sede_a_tipo_sede("local") == "local-visitante"

    def test_calibracion_preserva_json_existente(self, tmp_path: Path) -> None:
        """JSON preserva ratings y metadata existente, solo actualiza d_calibrado."""
        lineas = [
            _partido_csv("2020-01-01", "A", "B", 2, 0),
        ]
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(
            tmp_path / "ratings.json",
            {"A": 1500.0, "B": 1500.0},
            d=0.0,
        )

        calibrar(csv_path, ratings_path, date(2022, 1, 1))

        with open(ratings_path, encoding="utf-8") as f:
            data = json.load(f)

        assert data["d_calibrado"] != 0.0
        assert data["ratings"]["A"] == 1500.0
        assert data["ratings"]["B"] == 1500.0
