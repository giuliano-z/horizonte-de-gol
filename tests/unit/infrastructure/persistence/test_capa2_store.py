"""Persistencia de coeficientes de Capa 2 (ADR-006/008)."""

from datetime import date
from pathlib import Path

import pytest

from horizonte_de_gol.domain.entities import DiagnosticoCapa2, ParametrosCapa2
from horizonte_de_gol.infrastructure.persistence.capa2_store import (
    cargar_parametros_capa2,
    guardar_parametros_capa2,
)
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError

_PARAMS = ParametrosCapa2(coeficientes={"h2h": 0.33, "forma": 0.02}, fecha_corte=date(2026, 6, 11))
_DIAG = DiagnosticoCapa2(0.868, 0.863, 2104, 9, date(2024, 6, 11), date(2026, 6, 11))


def test_round_trip(tmp_path: Path) -> None:
    ruta = tmp_path / "c2.json"
    guardar_parametros_capa2(ruta, _PARAMS, _DIAG)
    assert cargar_parametros_capa2(ruta) == _PARAMS


def test_sin_archivo_pide_calibrar(tmp_path: Path) -> None:
    with pytest.raises(ArtefactoNoDisponibleError, match="capa2 calibrar"):
        cargar_parametros_capa2(tmp_path / "no.json")


@pytest.mark.parametrize(
    "contenido",
    [
        "{",
        '{"coeficientes": []}',
        '{"coeficientes": {"h2h": "x"}, "fecha_corte": "2026-06-11"}',
        '{"coeficientes": {"h2h": NaN}, "fecha_corte": "2026-06-11"}',
        '{"coeficientes": {"h2h": 0.3}}',
    ],
)
def test_corrupto(tmp_path: Path, contenido: str) -> None:
    ruta = tmp_path / "c2.json"
    ruta.write_text(contenido, encoding="utf-8")
    with pytest.raises(ArtefactoNoDisponibleError, match="capa2 calibrar"):
        cargar_parametros_capa2(ruta)
