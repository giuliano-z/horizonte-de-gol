"""Snapshot real de la web: modelo actual y retro entrenados en un tmp (una vez por sesion)."""

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient
from typer.testing import CliRunner

from horizonte_de_gol.cli.main import app as cli
from horizonte_de_gol.infrastructure.persistence.historial_remoto import HistorialNoDisponibleError
from horizonte_de_gol.infrastructure.persistence.historial_store import HistorialH
from horizonte_de_gol.web.app import crear_app
from horizonte_de_gol.web.clubes import SnapshotClubes, construir_clubes
from horizonte_de_gol.web.configuracion import ConfiguracionWeb
from horizonte_de_gol.web.pronosticos import LectorHistorial, ahora_utc
from horizonte_de_gol.web.seguridad import OpcionesSeguridad
from horizonte_de_gol.web.snapshot import SnapshotWeb, construir_snapshot

CORTE_ACTUAL = "2026-11-18"
CORTE_RETRO = "2026-06-11"
N_SIMULACIONES = 2000
CORTE_CLUBES = "2026-12-13"
CORTE_CLUBES_RETRO = "2026-01-01"
DATASET_CLUBES = "data/raw/clubes/argentina.csv"
CONFIG_CLUBES = "config/clubes.yaml"


def _entrenar(
    carpeta: Path,
    corte: str,
    dataset: str = "data/raw/international_results.csv",
    config: str = "config/default.yaml",
) -> None:
    runner = CliRunner()
    pasos = [
        ["elo", "calcular", dataset, "--salida", str(carpeta / "ratings.json")],
        ["elo", "calibrar", "--dataset", dataset, "--ratings", str(carpeta / "ratings.json")],
        [
            "dixon-coles",
            "estimar",
            "--dataset",
            dataset,
            "--salida",
            str(carpeta / "dixon_coles.json"),
        ],
        ["capa2", "calibrar", "--dataset", dataset, "--salida", str(carpeta / "capa2.json")],
    ]
    for paso in pasos:
        r = runner.invoke(cli, [*paso, "--fecha-corte", corte, "--config", config])
        assert r.exit_code == 0, r.output


@pytest.fixture(scope="session")
def config_web(tmp_path_factory: pytest.TempPathFactory) -> ConfiguracionWeb:
    actual = tmp_path_factory.mktemp("actual")
    retro = tmp_path_factory.mktemp("retro")
    clubes = tmp_path_factory.mktemp("clubes")
    clubes_retro = tmp_path_factory.mktemp("clubes_retro")
    _entrenar(actual, CORTE_ACTUAL)
    _entrenar(retro, CORTE_RETRO)
    _entrenar(clubes, CORTE_CLUBES, DATASET_CLUBES, CONFIG_CLUBES)
    _entrenar(clubes_retro, CORTE_CLUBES_RETRO, DATASET_CLUBES, CONFIG_CLUBES)
    return replace(
        ConfiguracionWeb.desde_entorno({}),
        artefactos_actual=actual,
        artefactos_retro=retro,
        artefactos_clubes=clubes,
        artefactos_clubes_retro=clubes_retro,
        n_simulaciones=N_SIMULACIONES,
    )


@pytest.fixture(scope="session")
def snapshot(config_web: ConfiguracionWeb) -> SnapshotWeb:
    return construir_snapshot(config_web)


@pytest.fixture(scope="session")
def clubes(config_web: ConfiguracionWeb) -> SnapshotClubes:
    return construir_clubes(config_web)


DESTACADOS_POR_JUGAR = """
destacados:
  - slug: final-de-prueba
    titulo: Final de prueba
    competicion: Liga Profesional
    fecha: 2027-06-06
    hora: "16:00"
    local: River Plate
    visitante: Rosario Central
    sede: neutral
    eliminacion: true
    modelo: clubes
    fuente: https://ejemplo.com/previa
    penales:
      fuente: https://ejemplo.com/penales
      nota: Nota de prueba.
      local: &pateadores
        - {nombre: Uno, convertidos: 9, pateados: 10}
        - {nombre: Dos, convertidos: 15, pateados: 20}
        - {nombre: Tres, convertidos: 0, pateados: 0}
        - {nombre: Cuatro, convertidos: 15, pateados: 22}
        - {nombre: Cinco, convertidos: 2, pateados: 4}
      visitante: *pateadores
  - slug: final-sin-pateadores
    titulo: Otra final
    competicion: Liga Profesional
    fecha: 2027-12-19
    local: River Plate
    visitante: Rosario Central
    sede: neutral
    eliminacion: true
    modelo: clubes
    fuente: https://ejemplo.com/previa
"""


@pytest.fixture(scope="session")
def clubes_por_jugar(
    config_web: ConfiguracionWeb, tmp_path_factory: pytest.TempPathFactory
) -> SnapshotClubes:
    """Destacados sin jugar ni congelar: los calcula el modelo al arrancar."""
    archivo = tmp_path_factory.mktemp("destacados") / "destacados.yaml"
    archivo.write_text(DESTACADOS_POR_JUGAR, encoding="utf-8")
    return construir_clubes(replace(config_web, destacados=archivo))


def sin_registro() -> HistorialH:
    raise HistorialNoDisponibleError("sin red en los tests")


@pytest.fixture(scope="session")
def app_web(snapshot: SnapshotWeb, clubes: SnapshotClubes) -> FastAPI:
    return crear_app(
        snapshot,
        clubes,
        OpcionesSeguridad(
            hosts_permitidos=("*",),
            proxy_de_confianza=False,
            limite_por_minuto=10_000,
            limite_estaticos_por_minuto=10_000,
        ),
        lector=LectorHistorial(sin_registro, ahora_utc),
        url_repo="https://github.com/ejemplo/horizonte-de-gol",
    )


@pytest.fixture
def cliente(app_web: FastAPI) -> TestClient:
    return TestClient(app_web)
