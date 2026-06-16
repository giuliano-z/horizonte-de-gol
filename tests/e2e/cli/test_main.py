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
