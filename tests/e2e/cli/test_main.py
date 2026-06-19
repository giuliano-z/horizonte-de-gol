"""E2E: la CLI expone --help para la app principal y cada subcomando. RNF-007."""

import pytest
from typer.testing import CliRunner

from horizonte_de_gol.cli.main import app

runner = CliRunner()


def test_help_general() -> None:
    resultado = runner.invoke(app, ["--help"])
    assert resultado.exit_code == 0


@pytest.mark.parametrize("subcomando", ["elo", "predecir", "pipeline", "backtest", "simular"])
def test_help_subcomandos(subcomando: str) -> None:
    resultado = runner.invoke(app, [subcomando, "--help"])
    assert resultado.exit_code == 0


def test_elo_calibrar_help_muestra_descripcion_y_ejemplo() -> None:
    """RNF-007: --help muestra descripcion + ejemplo."""
    resultado = runner.invoke(app, ["elo", "calibrar", "--help"])
    assert resultado.exit_code == 0
    assert "Calibra" in resultado.stdout
    assert "Ejemplo" in resultado.stdout


def test_predecir_elo_help_muestra_descripcion_y_ejemplo() -> None:
    """RNF-007: --help muestra descripcion + ejemplo."""
    resultado = runner.invoke(app, ["predecir", "elo", "--help"])
    assert resultado.exit_code == 0
    assert "Predice" in resultado.stdout
    assert "Ejemplo" in resultado.stdout
