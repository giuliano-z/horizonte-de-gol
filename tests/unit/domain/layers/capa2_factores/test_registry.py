"""Test del registry de factores de Capa 2. ADR-002 S3, RNF-005."""

from horizonte_de_gol.domain.layers import capa2_factores  # noqa: F401  (ejecuta los registros)
from horizonte_de_gol.domain.layers.capa2_factores.registry import factores_disponibles


def test_factores_esperados_estan_registrados() -> None:
    disponibles = factores_disponibles()
    assert {"forma", "h2h", "descanso", "plantel"} <= disponibles.keys()
