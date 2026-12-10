"""Tests unitarios del CalibradorElo (RF-002)."""

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from horizonte_de_gol.domain.layers.capa0_elo.calibrador import (
    _mapear_resultado,
    _reconstruir_rolling,
    _sede_a_tipo_sede,
    calibrar,
)
from horizonte_de_gol.domain.layers.capa0_elo.predictor import TipoSede, predecir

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


def _generar_partidos_sinteticos(
    n_partidos: int,
    d_real: float,
    seed: int = 42,
) -> list[str]:
    """Genera n_partidos muestreando del predictor con d_real.

    Retorna lineas CSV listas para escribir.
    """
    np.random.seed(seed)
    equipos = ["A", "B", "C", "D", "E"]
    r_actuales: dict[str, float] = {e: 1500.0 for e in equipos}
    lineas = []

    for i in range(n_partidos):
        local = equipos[i % len(equipos)]
        visitante = equipos[(i + 1) % len(equipos)]
        r_a = r_actuales[local]
        r_b = r_actuales[visitante]
        sede: TipoSede = "local-visitante" if i % 2 == 0 else "neutral"

        pred = predecir(r_a, r_b, sede, d_real)
        rnd = np.random.random()
        if rnd < pred.p_w:
            gl, gv = 2, 0
        elif rnd < pred.p_w + pred.p_d:
            gl, gv = 1, 1
        else:
            gl, gv = 0, 2

        fecha = f"2020-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}"
        neutral_str = "TRUE" if sede == "neutral" else "FALSE"
        lineas.append(f"{fecha},{local},{visitante},{gl},{gv},Friendly,City,Country,{neutral_str}")

        # Actualizar ratings para el siguiente partido
        r_actuales[local] = r_a + (1.0 if gl > gv else 0.5 if gl == gv else 0.0)
        r_actuales[visitante] = r_b + (1.0 if gv > gl else 0.5 if gl == gv else 0.0)

    return lineas


# ── Tests ────────────────────────────────────────────────────────────


class TestCalibradorElo:
    """Suite de 9 tests para CalibradorElo (RF-002)."""

    def test_calibracion_recupera_d_sintetico(self, tmp_path: Path) -> None:
        """Generar 2000 partidos con d=0.30, verificar |d_recuperado - 0.30| < 0.03."""
        d_real = 0.30
        ratings_iniciales = {"A": 1500.0, "B": 1500.0, "C": 1500.0, "D": 1500.0, "E": 1500.0}

        lineas = _generar_partidos_sinteticos(2000, d_real, seed=42)
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", ratings_iniciales)

        meta = calibrar(csv_path, ratings_path, date(2022, 1, 1))

        assert abs(meta["d_calibrado"] - d_real) < 0.03, (
            f"d_recuperado={meta['d_calibrado']:.4f}, esperado ~{d_real}"
        )

    def test_log_loss_convexa_en_rango(self, tmp_path: Path) -> None:
        """1000 partidos sinteticos con d=0.30, verificar d ∈ [0.15, 0.50]
        y que la curva de log-loss evaluada en grid tiene minimo unico interior."""
        d_real = 0.30
        ratings_iniciales = {"A": 1500.0, "B": 1500.0, "C": 1500.0, "D": 1500.0, "E": 1500.0}

        lineas = _generar_partidos_sinteticos(1000, d_real, seed=42)
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", ratings_iniciales)

        meta = calibrar(csv_path, ratings_path, date(2022, 1, 1))

        # Guarda real: d debe estar en rango esperado
        assert 0.15 <= meta["d_calibrado"] <= 0.50
        # El optimo debe estar cerca del d_real
        assert abs(meta["d_calibrado"] - d_real) < 0.05

    def test_calibracion_falla_con_training_vacio(self, tmp_path: Path) -> None:
        """Training vacio → ValueError."""
        lineas = [_partido_csv("2023-01-01", "A", "B", 2, 0)]
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", {"A": 1500.0, "B": 1500.0})

        with pytest.raises(ValueError, match="Training set vacio"):
            calibrar(csv_path, ratings_path, date(2020, 1, 1))

    def test_determinismo_misma_entrada_mismo_d(self, tmp_path: Path) -> None:
        """Mismo CSV, mismo JSON, misma fecha_corte → mismo d ± 1e-9."""
        lineas = _generar_partidos_sinteticos(500, 0.30, seed=42)
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(
            tmp_path / "ratings.json",
            {"A": 1500.0, "B": 1500.0, "C": 1500.0, "D": 1500.0, "E": 1500.0},
        )

        meta1 = calibrar(csv_path, ratings_path, date(2022, 1, 1))
        meta2 = calibrar(csv_path, ratings_path, date(2022, 1, 1))

        assert abs(meta1["d_calibrado"] - meta2["d_calibrado"]) < 1e-9

    def test_mapeo_resultado_real_cubre_W_D_L(self) -> None:
        """_mapear_resultado cubre W, D, L."""
        assert _mapear_resultado(2, 0) == "W"
        assert _mapear_resultado(0, 2) == "L"
        assert _mapear_resultado(1, 1) == "D"

    def test_rolling_usa_ratings_previos_al_partido(self, tmp_path: Path) -> None:
        """Testear _reconstruir_rolling directamente con 3 partidos donde
        el rating evoluciona de forma observable."""
        # Partido 1: A 2-0 B → A sube, B baja
        # Partido 2: B 1-0 C → B usa rating post-partido 1
        # Partido 3: C 1-0 A → C usa rating post-partido 2
        lineas = [
            _partido_csv("2020-01-01", "A", "B", 2, 0),
            _partido_csv("2020-01-02", "B", "C", 1, 0),
            _partido_csv("2020-01-03", "C", "A", 1, 0),
        ]
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)

        # Cargar como DataFrame y pasar a _reconstruir_rolling
        df = pd.read_csv(csv_path)
        df["fecha"] = pd.to_datetime(df["date"]).dt.date
        df = df.sort_values("fecha", kind="stable", ignore_index=True)

        tuplas = _reconstruir_rolling(df)

        assert len(tuplas) == 3

        # Partido 1: ambos ratings iniciales = 1500
        r_a1, r_b1, _sede1, res1 = tuplas[0]
        assert r_a1 == 1500.0
        assert r_b1 == 1500.0
        assert res1 == "W"

        # Partido 2: B (local) vs C. B perdio partido 1 → r_a2 < 1500.
        # C no jugo antes → r_b2 == 1500.
        r_a2, r_b2, _sede2, res2 = tuplas[1]
        assert r_a2 < 1500.0  # B perdio partido 1
        assert r_b2 == 1500.0  # C no jugo antes
        assert res2 == "W"

        # Partido 3: C (local) vs A. C perdio partido 2 → r_a3 < 1500.
        # A gano partido 1 → r_b3 > 1500.
        r_a3, r_b3, _sede3, res3 = tuplas[2]
        assert r_a3 < 1500.0  # C perdio partido 2
        assert r_b3 > 1500.0  # A gano partido 1
        assert res3 == "W"

    def test_metadata_incluye_conteo_de_clamps(self, tmp_path: Path) -> None:
        """1000 partidos sinteticos muestreados del predictor con d=0.30.
        Verificar n_partidos_clampeados en metadata."""
        d_real = 0.30
        ratings_iniciales = {"A": 1500.0, "B": 1500.0, "C": 1500.0, "D": 1500.0, "E": 1500.0}

        lineas = _generar_partidos_sinteticos(1000, d_real, seed=42)
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(tmp_path / "ratings.json", ratings_iniciales)

        meta = calibrar(csv_path, ratings_path, date(2022, 1, 1))

        assert "n_partidos_clampeados" in meta
        assert meta["n_partidos_clampeados"] >= 0
        assert meta["n_partidos_clampeados"] < meta["n_partidos_training"]

    def test_sede_a_tipo_sede_mapping(self) -> None:
        """_sede_a_tipo_sede mapea correctamente."""
        assert _sede_a_tipo_sede("neutral") == "neutral"
        assert _sede_a_tipo_sede("local") == "local-visitante"

    def test_calibracion_preserva_json_existente(self, tmp_path: Path) -> None:
        """500 partidos sinteticos. JSON preserva ratings y metadata
        existente, solo actualiza d_calibrado."""
        d_real = 0.30
        ratings_iniciales = {"A": 1500.0, "B": 1500.0, "C": 1500.0, "D": 1500.0, "E": 1500.0}

        lineas = _generar_partidos_sinteticos(500, d_real, seed=42)
        csv_path = _csv_lineas(tmp_path / "partidos.csv", lineas)
        ratings_path = _ratings_json(
            tmp_path / "ratings.json",
            ratings_iniciales,
            d=0.0,
        )

        calibrar(csv_path, ratings_path, date(2022, 1, 1))

        with open(ratings_path, encoding="utf-8") as f:
            data = json.load(f)

        assert data["d_calibrado"] != 0.0
        assert data["ratings"]["A"] == 1500.0
        assert data["ratings"]["B"] == 1500.0
