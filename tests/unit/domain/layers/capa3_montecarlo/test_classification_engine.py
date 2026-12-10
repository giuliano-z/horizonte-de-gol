"""ClassificationEngine y ordenar_por_criterios (ADR-004, ADR-009, RNF-003/004)."""

import numpy as np
import pytest

from horizonte_de_gol.domain.entities import (
    CriterioClasificacion,
    Equipo,
    PosicionGrupo,
)
from horizonte_de_gol.domain.interfaces.clasificacion import ProtocoloSeleccionClasificados
from horizonte_de_gol.domain.layers.capa3_montecarlo.clasificacion import (
    ClassificationEngine,
    ordenar_por_criterios,
)

_LETRAS = "ABCDEFGHIJKL"
_CRITERIO_2026 = CriterioClasificacion(primeros=12, segundos=12, mejores_terceros=8)


def _tabla(letra: str, tercero: dict[str, int] | None = None) -> list[PosicionGrupo]:
    """Grupo de 4; el tercero tiene las estadisticas que se pasen."""
    stats = {"puntos": 3, "diferencia_goles": 0, "goles_a_favor": 3, "tarjetas": 5}
    stats.update(tercero or {})
    filas = []
    for posicion in range(1, 5):
        base = (
            stats
            if posicion == 3
            else {
                "puntos": 10 - 3 * posicion,
                "diferencia_goles": 0,
                "goles_a_favor": 2,
                "tarjetas": 0,
            }
        )
        filas.append(
            PosicionGrupo(
                equipo=Equipo(f"{letra}{posicion}"), grupo=letra, posicion=posicion, **base
            )
        )
    return filas


def _rng() -> np.random.Generator:
    return np.random.default_rng(42)


def test_implementa_el_protocolo() -> None:
    assert isinstance(ClassificationEngine(), ProtocoloSeleccionClasificados)


def test_sin_mejores_terceros() -> None:
    tablas = {g: _tabla(g) for g in "ABCD"}
    criterio = CriterioClasificacion(
        primeros=4, segundos=4, mejores_terceros=0, criterios_desempate=("puntos",)
    )
    r = ClassificationEngine().seleccionar(tablas, criterio, _rng())
    assert r.mejores_terceros == []
    assert [e.nombre for e in r.primeros] == ["A1", "B1", "C1", "D1"]
    assert r.posiciones_bracket["2C"] == Equipo("C2")
    assert len(r.clasificados) == 8


def test_seleccion_basica() -> None:
    """Puntos distintos: pasan los 8 terceros con mas puntos, en orden."""
    tablas = {g: _tabla(g, {"puntos": i}) for i, g in enumerate(_LETRAS)}
    r = ClassificationEngine().seleccionar(tablas, _CRITERIO_2026, _rng())
    assert [e.nombre for e in r.mejores_terceros] == [f"{g}3" for g in "LKJIHGFE"]
    assert r.posiciones_bracket["3L"] == Equipo("L3")
    assert "3A" not in r.posiciones_bracket


def test_desempate_por_diferencia_de_goles() -> None:
    tablas = {g: _tabla(g, {"puntos": 9 if g < "H" else 0}) for g in _LETRAS}
    tablas["H"] = _tabla("H", {"puntos": 4, "diferencia_goles": 2})
    tablas["I"] = _tabla("I", {"puntos": 4, "diferencia_goles": 1})
    r = ClassificationEngine().seleccionar(tablas, _CRITERIO_2026, _rng())
    assert Equipo("H3") in r.mejores_terceros
    assert Equipo("I3") not in r.mejores_terceros


def test_desempate_por_tarjetas() -> None:
    """Menos tarjetas es mejor (fair play)."""
    tablas = {g: _tabla(g, {"puntos": 9 if g < "H" else 0}) for g in _LETRAS}
    tablas["H"] = _tabla("H", {"puntos": 4, "tarjetas": 7})
    tablas["I"] = _tabla("I", {"puntos": 4, "tarjetas": 2})
    r = ClassificationEngine().seleccionar(tablas, _CRITERIO_2026, _rng())
    assert Equipo("I3") in r.mejores_terceros
    assert Equipo("H3") not in r.mejores_terceros


def test_desempate_por_sorteo_es_determinista() -> None:
    tablas = {g: _tabla(g, {"puntos": 9 if g < "H" else 0}) for g in _LETRAS}
    tablas["H"] = _tabla("H", {"puntos": 4})
    tablas["I"] = _tabla("I", {"puntos": 4})
    motor = ClassificationEngine()
    primera = motor.seleccionar(tablas, _CRITERIO_2026, np.random.default_rng(7))
    segunda = motor.seleccionar(tablas, _CRITERIO_2026, np.random.default_rng(7))
    assert primera.mejores_terceros == segunda.mejores_terceros
    assert (Equipo("H3") in primera.mejores_terceros) != (Equipo("I3") in primera.mejores_terceros)


def test_sorteo_reparte_entre_empatados() -> None:
    """Con seeds distintos, el sorteo no favorece siempre al mismo."""
    tablas = {g: _tabla(g, {"puntos": 9 if g < "H" else 0}) for g in _LETRAS}
    tablas["H"] = _tabla("H", {"puntos": 4})
    tablas["I"] = _tabla("I", {"puntos": 4})
    ganadores = {
        Equipo("H3")
        in ClassificationEngine()
        .seleccionar(tablas, _CRITERIO_2026, np.random.default_rng(s))
        .mejores_terceros
        for s in range(30)
    }
    assert ganadores == {True, False}


def test_cantidad_exacta_de_clasificados() -> None:
    tablas = {g: _tabla(g) for g in _LETRAS}
    r = ClassificationEngine().seleccionar(tablas, _CRITERIO_2026, _rng())
    assert len(r.mejores_terceros) == 8
    assert len(r.clasificados) == 32
    assert len(set(r.clasificados)) == 32


def test_criterio_invalido_lanza_excepcion() -> None:
    with pytest.raises(ValueError, match="inválidos"):
        CriterioClasificacion(
            primeros=12, segundos=12, mejores_terceros=8, criterios_desempate=("goles", "sorteo")
        )
    with pytest.raises(ValueError, match="sorteo"):
        CriterioClasificacion(
            primeros=12, segundos=12, mejores_terceros=8, criterios_desempate=("puntos",)
        )
    with pytest.raises(ValueError, match="último"):
        CriterioClasificacion(
            primeros=12, segundos=12, mejores_terceros=8, criterios_desempate=("sorteo", "puntos")
        )


def test_tabla_desordenada_falla() -> None:
    tablas = {g: _tabla(g) for g in _LETRAS}
    tablas["B"] = list(reversed(tablas["B"]))
    with pytest.raises(ValueError, match="grupo B"):
        ClassificationEngine().seleccionar(tablas, _CRITERIO_2026, _rng())


def test_cupos_imposibles_fallan() -> None:
    tablas = {g: _tabla(g) for g in "ABCD"}
    criterio = CriterioClasificacion(primeros=3, segundos=4, mejores_terceros=0)
    with pytest.raises(ValueError, match="primeros=3"):
        ClassificationEngine().seleccionar(tablas, criterio, _rng())
    pocos = CriterioClasificacion(primeros=4, segundos=4, mejores_terceros=6)
    with pytest.raises(ValueError, match="6 mejores terceros"):
        ClassificationEngine().seleccionar(tablas, pocos, _rng())


class TestOrdenarPorCriterios:
    def test_ordena_descendente_y_desempata_en_orden(self) -> None:
        puntos = np.array([[3, 6, 6, 1]])
        dg = np.array([[0, 1, 2, 5]])
        orden = ordenar_por_criterios(
            {"puntos": puntos, "diferencia_goles": dg}, ["puntos", "diferencia_goles"], _rng()
        )
        assert orden.tolist() == [[2, 1, 0, 3]]

    def test_vectorizado_por_fila(self) -> None:
        puntos = np.array([[1, 2, 3], [3, 2, 1]])
        orden = ordenar_por_criterios({"puntos": puntos}, ["puntos"], _rng())
        assert orden.tolist() == [[2, 1, 0], [0, 1, 2]]

    def test_sin_sorteo_el_empate_conserva_el_orden(self) -> None:
        orden = ordenar_por_criterios({"puntos": np.array([[1, 1, 1]])}, ["puntos"], _rng())
        assert orden.tolist() == [[0, 1, 2]]

    def test_lo_que_sigue_al_sorteo_no_se_usa(self) -> None:
        orden = ordenar_por_criterios(
            {"puntos": np.array([[1, 1]])}, ["puntos", "sorteo", "inexistente"], _rng()
        )
        assert sorted(orden[0].tolist()) == [0, 1]

    def test_criterio_sin_datos_falla(self) -> None:
        with pytest.raises(ValueError, match="goles_a_favor"):
            ordenar_por_criterios({"puntos": np.array([[1]])}, ["goles_a_favor"], _rng())

    def test_sin_criterios_falla(self) -> None:
        with pytest.raises(ValueError, match="al menos un criterio"):
            ordenar_por_criterios({"puntos": np.array([[1]])}, [], _rng())

    def test_formas_distintas_fallan(self) -> None:
        with pytest.raises(ValueError, match="misma forma"):
            ordenar_por_criterios(
                {"puntos": np.array([[1, 2]]), "goles_a_favor": np.array([[1, 2, 3]])},
                ["puntos", "goles_a_favor"],
                _rng(),
            )

    def test_sorteo_primero_toma_la_forma_de_las_estadisticas(self) -> None:
        orden = ordenar_por_criterios({"puntos": np.array([[1, 1, 1]])}, ["sorteo"], _rng())
        assert sorted(orden[0].tolist()) == [0, 1, 2]
        with pytest.raises(ValueError, match="forma"):
            ordenar_por_criterios({}, ["sorteo"], _rng())
