"""Test del registry de factores de Capa 2. ADR-002 S3, RNF-005."""

import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa2
from horizonte_de_gol.domain.layers import capa2_factores  # noqa: F401  (ejecuta los registros)
from horizonte_de_gol.domain.layers.capa2_factores.registry import (
    factores_disponibles,
    registrar_factor,
)


def test_factores_esperados_estan_registrados() -> None:
    disponibles = factores_disponibles()
    assert {"forma", "h2h", "descanso", "plantel"} <= disponibles.keys()


def test_cada_fabrica_construye_un_factor_con_su_nombre() -> None:
    for nombre, fabrica in factores_disponibles().items():
        assert fabrica(ConfiguracionCapa2(), 0.5).nombre == nombre


def test_registrar_dos_veces_el_mismo_nombre_falla() -> None:
    with pytest.raises(ValueError, match="ya registrado"):
        registrar_factor("forma")(factores_disponibles()["forma"])
