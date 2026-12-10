"""Snapshot real de la web: modelo actual y retro entrenados en un tmp (una vez por sesion)."""

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient
from typer.testing import CliRunner

from horizonte_de_gol.cli.main import app as cli
from horizonte_de_gol.web.app import crear_app
from horizonte_de_gol.web.configuracion import ConfiguracionWeb
from horizonte_de_gol.web.seguridad import OpcionesSeguridad
from horizonte_de_gol.web.snapshot import SnapshotWeb, construir_snapshot

CORTE_ACTUAL = "2026-11-18"
CORTE_RETRO = "2026-06-11"
N_SIMULACIONES = 2000


def _entrenar(carpeta: Path, corte: str) -> None:
    runner = CliRunner()
    pasos = [
        ["elo", "calcular", "--salida", str(carpeta / "ratings.json")],
        ["elo", "calibrar", "--ratings", str(carpeta / "ratings.json")],
        ["dixon-coles", "estimar", "--salida", str(carpeta / "dixon_coles.json")],
        ["capa2", "calibrar", "--salida", str(carpeta / "capa2.json")],
    ]
    for paso in pasos:
        r = runner.invoke(cli, [*paso, "--fecha-corte", corte])
        assert r.exit_code == 0, r.output


@pytest.fixture(scope="session")
def config_web(tmp_path_factory: pytest.TempPathFactory) -> ConfiguracionWeb:
    actual = tmp_path_factory.mktemp("actual")
    retro = tmp_path_factory.mktemp("retro")
    _entrenar(actual, CORTE_ACTUAL)
    _entrenar(retro, CORTE_RETRO)
    return replace(
        ConfiguracionWeb.desde_entorno({}),
        artefactos_actual=actual,
        artefactos_retro=retro,
        n_simulaciones=N_SIMULACIONES,
    )


@pytest.fixture(scope="session")
def snapshot(config_web: ConfiguracionWeb) -> SnapshotWeb:
    return construir_snapshot(config_web)


@pytest.fixture(scope="session")
def app_web(snapshot: SnapshotWeb) -> FastAPI:
    return crear_app(
        snapshot,
        OpcionesSeguridad(
            hosts_permitidos=("*",), proxy_de_confianza=False, limite_por_minuto=10_000
        ),
        url_repo="https://github.com/ejemplo/horizonte-de-gol",
    )


@pytest.fixture
def cliente(app_web: FastAPI) -> TestClient:
    return TestClient(app_web)
