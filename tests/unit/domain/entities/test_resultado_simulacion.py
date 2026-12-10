"""ProbabilidadesEquipo y ordenar_resumen (RF-012)."""

import pytest

from horizonte_de_gol.domain.entities import Equipo, ProbabilidadesEquipo
from horizonte_de_gol.domain.layers.capa3_montecarlo.resumen import ordenar_resumen


def _fila(nombre: str, campeon: float, clasifica: float = 0.9) -> ProbabilidadesEquipo:
    return ProbabilidadesEquipo(
        equipo=Equipo(nombre),
        grupo="A",
        p_posicion=(0.5, 0.3, 0.15, 0.05),
        p_mejor_tercero=0.1,
        p_clasifica=clasifica,
        p_octavos=0.6,
        p_cuartos=0.4,
        p_semis=0.3,
        p_final=0.2,
        p_campeon=campeon,
    )


def test_fuera_de_rango_falla() -> None:
    with pytest.raises(ValueError, match="fuera de"):
        _fila("X", 1.5)


def test_rondas_crecientes_fallan() -> None:
    with pytest.raises(ValueError, match="no crecientes"):
        _fila("X", 0.1, clasifica=0.5)


def test_ordenar_por_columna_y_nombre() -> None:
    filas = [_fila("B", 0.1), _fila("A", 0.1), _fila("C", 0.2)]
    assert [f.equipo.nombre for f in ordenar_resumen(filas)] == ["C", "A", "B"]
    ascendente = ordenar_resumen(filas, "p_campeon", descendente=False)
    assert [f.equipo.nombre for f in ascendente] == ["A", "B", "C"]


def test_columna_invalida_falla() -> None:
    with pytest.raises(ValueError, match="invalida"):
        ordenar_resumen([_fila("A", 0.1)], "p_goleador")
