"""DefinicionTorneo (ADR-009): validaciones de coherencia de grupos y llave."""

from dataclasses import replace
from datetime import date

import pytest

from horizonte_de_gol.domain.entities import (
    CriterioClasificacion,
    CruceEliminatorio,
    DefinicionTorneo,
    Equipo,
    Partido,
    TipoSede,
)

_CRITERIOS = ("puntos", "diferencia_goles", "goles_a_favor", "sorteo")


def _grupos() -> dict[str, tuple[Equipo, ...]]:
    return {g: tuple(Equipo(f"{g}{i}") for i in range(1, 4)) for g in "AB"}


def _partidos(grupos: dict[str, tuple[Equipo, ...]]) -> tuple[Partido, ...]:
    return tuple(
        Partido(e[i], e[j], date(2026, 6, 12), TipoSede.NEUTRAL)
        for e in grupos.values()
        for i, j in ((0, 1), (0, 2), (1, 2))
    )


_LLAVE = (
    CruceEliminatorio(1, "semis", "1A", "2B"),
    CruceEliminatorio(2, "semis", "1B", "2A"),
    CruceEliminatorio(3, "final", "W1", "W2"),
)


def _torneo(**cambios: object) -> DefinicionTorneo:
    grupos = _grupos()
    base = DefinicionTorneo(
        nombre="T",
        competicion="Copa T",
        fecha_inicio=date(2026, 6, 11),
        grupos=grupos,
        partidos_grupo=_partidos(grupos),
        criterio=CriterioClasificacion(2, 2, 0, _CRITERIOS),
        criterios_grupo=_CRITERIOS,
        llave=_LLAVE,
    )
    return replace(base, **cambios)  # type: ignore[arg-type]


def test_torneo_valido() -> None:
    t = _torneo()
    assert [e.nombre for e in t.equipos] == ["A1", "A2", "A3", "B1", "B2", "B3"]
    assert t.grupo_de(Equipo("B2")) == "B"
    with pytest.raises(KeyError):
        t.grupo_de(Equipo("Z"))


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"grupos": {"A": (Equipo("A1"),), "B": _grupos()["B"]}}, "menos de 2"),
        (
            {"grupos": {"A": _grupos()["A"], "B": (Equipo("A1"), Equipo("B2"), Equipo("B3"))}},
            "repetidos",
        ),
        ({"partidos_grupo": _partidos(_grupos())[:-1]}, "se esperaban 3"),
        ({"criterios_grupo": ("puntos", "goles")}, "invalido"),
        ({"competicion": " "}, "competicion"),
        ({"criterios_grupo": ("puntos",)}, "sorteo"),
        ({"criterios_grupo": ("sorteo", "puntos")}, "ultimo"),
        ({"llave": ()}, "sin llave|no tiene llave"),
        (
            {"llave": (*_LLAVE[:2], CruceEliminatorio(3, "final", "W1", "W9"))},
            "no es un cruce anterior",
        ),
        ({"llave": (*_LLAVE[:2], CruceEliminatorio(3, "final", "W1", "X1"))}, "origen invalido"),
        ({"llave": (CruceEliminatorio(1, "semis", "1A", "2Z"), *_LLAVE[1:])}, "grupo inexistente"),
        ({"llave": (*_LLAVE[:2], CruceEliminatorio(3, "semis", "W1", "W2"))}, "final"),
        ({"llave": (*_LLAVE[:2], CruceEliminatorio(3, "tercer", "W1", "W2"))}, "Ronda invalida"),
        ({"llave": (_LLAVE[0], CruceEliminatorio(1, "semis", "1B", "2A"), _LLAVE[2])}, "repetido"),
        (
            {"llave": (*_LLAVE, CruceEliminatorio(4, "final", "W1", "W2"))},
            "dos cruces",
        ),
        (
            {
                "llave": (
                    CruceEliminatorio(1, "cuartos", "1A", "2B"),
                    CruceEliminatorio(2, "cuartos", "1B", "2A"),
                    CruceEliminatorio(3, "final", "W1", "W2"),
                )
            },
            "sin saltos",
        ),
        (
            {
                "llave": (
                    CruceEliminatorio(1, "semis", "1A", "2B"),
                    CruceEliminatorio(2, "semis", "1B", "2A"),
                    CruceEliminatorio(5, "semis", "W1", "1A"),
                    CruceEliminatorio(3, "final", "W5", "W2"),
                )
            },
            "dos veces",
        ),
        (
            {
                "llave": (
                    CruceEliminatorio(1, "semis", "1A", "3AB"),
                    CruceEliminatorio(2, "semis", "1B", "2A"),
                    CruceEliminatorio(3, "final", "W1", "W2"),
                )
            },
            "lugares para terceros",
        ),
        (
            {
                "llave": (
                    CruceEliminatorio(1, "semis", "1A", "2B"),
                    CruceEliminatorio(2, "semis", "1B", "2A"),
                    CruceEliminatorio(4, "semis", "2A", "1B"),
                    CruceEliminatorio(3, "final", "W1", "W2"),
                )
            },
            "no sigue en la llave",
        ),
    ],
)
def test_torneos_invalidos(cambios: dict[str, object], mensaje: str) -> None:
    with pytest.raises(ValueError, match=mensaje):
        _torneo(**cambios)


def test_partido_entre_grupos_distintos_falla() -> None:
    partidos = list(_partidos(_grupos()))
    partidos[0] = Partido(Equipo("A1"), Equipo("B1"), date(2026, 6, 12), TipoSede.NEUTRAL)
    with pytest.raises(ValueError, match="mismo grupo"):
        _torneo(partidos_grupo=tuple(partidos))


def test_terceros_con_grupos_de_dos_falla() -> None:
    grupos = {g: (Equipo(f"{g}1"), Equipo(f"{g}2")) for g in "AB"}
    partidos = tuple(
        Partido(e[0], e[1], date(2026, 6, 12), TipoSede.NEUTRAL) for e in grupos.values()
    )
    with pytest.raises(ValueError, match="al menos 3"):
        _torneo(
            grupos=grupos,
            partidos_grupo=partidos,
            criterio=CriterioClasificacion(2, 0, 1, _CRITERIOS),
            llave=(
                CruceEliminatorio(1, "semis", "1A", "3AB"),
                CruceEliminatorio(2, "semis", "1B", "2A"),
                CruceEliminatorio(3, "final", "W1", "W2"),
            ),
        )
