"""Llave (RF-011, ADR-009): asignacion de terceros y simulacion de cruces."""

import numpy as np
import pytest

from horizonte_de_gol.domain.entities import CruceEliminatorio
from horizonte_de_gol.domain.layers.capa3_montecarlo.bracket import (
    CupoTercero,
    ProbabilidadesCruce,
    asignar_terceros,
    simular_llave,
)

_CUPOS = [
    CupoTercero(1, "b", frozenset("AB")),
    CupoTercero(2, "b", frozenset("BC")),
    CupoTercero(3, "a", frozenset("AC")),
]


def test_asignacion_valida_y_determinista() -> None:
    asignacion = asignar_terceros(_CUPOS, frozenset("ABC"))
    assert asignacion == {"1b": "A", "2b": "B", "3a": "C"}
    assert asignar_terceros(_CUPOS, frozenset("ABC")) == asignacion


def test_backtracking_cuando_el_primero_bloquea() -> None:
    cupos = [CupoTercero(1, "b", frozenset("AB")), CupoTercero(2, "b", frozenset("A"))]
    assert asignar_terceros(cupos, frozenset("AB")) == {"1b": "B", "2b": "A"}


def test_asignacion_imposible_falla() -> None:
    cupos = [CupoTercero(1, "b", frozenset("A")), CupoTercero(2, "b", frozenset("A"))]
    with pytest.raises(ValueError, match="No hay forma"):
        asignar_terceros(cupos, frozenset("AB"))
    with pytest.raises(ValueError, match="cupos"):
        asignar_terceros(cupos, frozenset("ABC"))


def _llave() -> tuple[CruceEliminatorio, ...]:
    return (
        CruceEliminatorio(1, "semis", "1A", "2B"),
        CruceEliminatorio(2, "semis", "1B", "2A", pais_sede="X"),
        CruceEliminatorio(3, "final", "W1", "W2"),
    )


def _origenes(n: int) -> dict[str, np.ndarray]:
    return {k: np.full(n, i, dtype=np.intp) for i, k in enumerate(["1A", "2B", "1B", "2A"])}


def test_gana_el_de_probabilidad_uno() -> None:
    # neutral[i, j] = 1 si i < j: siempre gana el de indice menor.
    neutral = np.triu(np.ones((4, 4)), k=1) + np.tril(np.zeros((4, 4)))
    probs = ProbabilidadesCruce(neutral=neutral, como_local={})
    llave = simular_llave(_llave(), _origenes(100), {}, probs, np.random.default_rng(1))
    assert np.all(llave.ganadores[1] == 0)
    assert np.all(llave.ganadores[2] == 2)
    assert np.all(llave.ganadores[3] == 0)
    a, b = llave.jugadores[3]
    assert np.all(a == 0) and np.all(b == 2)


def test_el_anfitrion_usa_su_probabilidad_de_local() -> None:
    neutral = np.triu(np.ones((4, 4)), k=1)
    # El 3 (2A) es anfitrion del cruce 2: de local le gana a cualquiera.
    probs = ProbabilidadesCruce(neutral=neutral, como_local={3: np.ones(4)})
    llave = simular_llave(_llave(), _origenes(100), {2: 3}, probs, np.random.default_rng(1))
    assert np.all(llave.ganadores[2] == 3)
    # Si el anfitrion juega del lado a, tambien.
    probs_b = ProbabilidadesCruce(neutral=neutral, como_local={2: np.zeros(4)})
    llave_b = simular_llave(_llave(), _origenes(100), {2: 2}, probs_b, np.random.default_rng(1))
    assert np.all(llave_b.ganadores[2] == 3)


def test_origen_sin_resolver_falla() -> None:
    probs = ProbabilidadesCruce(neutral=np.full((4, 4), 0.5), como_local={})
    origenes = _origenes(10)
    del origenes["2A"]
    with pytest.raises(KeyError):
        simular_llave(_llave(), origenes, {}, probs, np.random.default_rng(1))
