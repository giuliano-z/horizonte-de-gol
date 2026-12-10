"""Persistencia de parametros Dixon-Coles (RF-003/004, ADR-006)."""

import json
from datetime import date
from pathlib import Path

import pytest

from horizonte_de_gol.domain.entities import (
    DiagnosticoDixonColes,
    Equipo,
    ParametrosCapa1,
    ParametrosEquipoDC,
)
from horizonte_de_gol.infrastructure.persistence.dixon_coles_store import (
    cargar_parametros_capa1,
    guardar_parametros_capa1,
)
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError

_PARAMS = ParametrosCapa1(
    equipos={
        Equipo("Argentina"): ParametrosEquipoDC(1.06, 1.46, False, 77),
        Equipo("Tuvalu"): ParametrosEquipoDC(-1.2, -1.4, True, 2),
    },
    intercepto=0.097,
    gamma=0.24,
    rho=-0.07,
    por_defecto=ParametrosEquipoDC(-0.01, -0.01, True, 0),
    fecha_referencia=date(2026, 6, 11),
)
_DIAG = DiagnosticoDixonColes(-3870.8, 6172, 217, 120, 170, date(2026, 6, 11))


def test_round_trip(tmp_path: Path) -> None:
    ruta = tmp_path / "sub" / "dc.json"
    guardar_parametros_capa1(ruta, _PARAMS, _DIAG)
    assert cargar_parametros_capa1(ruta) == _PARAMS
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert datos["diagnostico"]["n_partidos"] == 6172
    assert list(datos["equipos"]) == ["Argentina", "Tuvalu"]


def test_sin_archivo_pide_correr_estimar(tmp_path: Path) -> None:
    with pytest.raises(ArtefactoNoDisponibleError, match="dixon-coles estimar"):
        cargar_parametros_capa1(tmp_path / "no.json")


@pytest.mark.parametrize(
    "contenido",
    [
        "{",
        "[]",
        '{"equipos": {}}',
        '{"equipos": {}, "intercepto": 0, "gamma": 0, "rho": 0.9, "fecha_referencia": "2026-01-01",'
        ' "por_defecto": {"alpha": 0, "beta": 0, "baja_confianza": true, "n_partidos": 0}}',
        '{"equipos": {"A": {"alpha": 0, "beta": 0, "baja_confianza": "no", "n_partidos": 1}},'
        ' "intercepto": 0, "gamma": 0, "rho": 0, "fecha_referencia": "2026-01-01",'
        ' "por_defecto": {"alpha": 0, "beta": 0, "baja_confianza": true, "n_partidos": 0}}',
    ],
)
def test_artefacto_corrupto_falla_explicito(tmp_path: Path, contenido: str) -> None:
    ruta = tmp_path / "dc.json"
    ruta.write_text(contenido, encoding="utf-8")
    with pytest.raises(ArtefactoNoDisponibleError, match="dixon-coles estimar"):
        cargar_parametros_capa1(ruta)
