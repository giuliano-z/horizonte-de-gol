"""Capa 3 - llave eliminatoria vectorizada (RF-011, ADR-009)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from horizonte_de_gol.domain.entities.torneo import CruceEliminatorio

Array = npt.NDArray[np.float64]
Indices = npt.NDArray[np.intp]


@dataclass(frozen=True)
class CupoTercero:
    """Un lugar de la llave para un mejor tercero: cruce, lado ('a'/'b') y grupos posibles."""

    cruce: int
    lado: str
    grupos_permitidos: frozenset[str]

    @property
    def clave(self) -> str:
        return f"{self.cruce}{self.lado}"


def asignar_terceros(cupos: Sequence[CupoTercero], grupos: frozenset[str]) -> dict[str, str]:
    """Reparte los terceros clasificados de `grupos` entre los `cupos` (ADR-009).

    Aproximacion determinista al Anexo C de la FIFA: los cupos se recorren en
    el orden de la llave y cada uno toma el grupo permitido alfabeticamente
    menor que todavia deja completar la asignacion (backtracking). Siempre
    devuelve la misma asignacion para la misma combinacion.

    Raises:
        ValueError: si la cantidad no coincide o no existe una asignacion valida.
    """
    if len(grupos) != len(cupos):
        raise ValueError(f"Hay {len(grupos)} terceros para {len(cupos)} cupos.")
    asignacion: dict[str, str] = {}

    def resolver(i: int, libres: frozenset[str]) -> bool:
        if i == len(cupos):
            return True
        for grupo in sorted(cupos[i].grupos_permitidos & libres):
            asignacion[cupos[i].clave] = grupo
            if resolver(i + 1, libres - {grupo}):
                return True
        asignacion.pop(cupos[i].clave, None)
        return False

    if not resolver(0, grupos):
        raise ValueError(
            f"No hay forma de ubicar a los terceros de {''.join(sorted(grupos))} en la llave."
        )
    return asignacion


@dataclass(frozen=True)
class ProbabilidadesCruce:
    """P(el equipo i elimina al j) para todo par, en cancha neutral y como local.

    `neutral[i, j]` vale para un cruce sin anfitrion. `como_local[h][j]` es la
    probabilidad de que el anfitrion h elimine a j jugando en su pais.
    """

    neutral: Array
    como_local: Mapping[int, Array]


@dataclass(frozen=True)
class LlaveSimulada:
    """Por cruce, quien jugo (a, b) y quien gano, en cada simulacion."""

    jugadores: Mapping[int, tuple[Indices, Indices]]
    ganadores: Mapping[int, Indices]


def simular_llave(
    llave: Sequence[CruceEliminatorio],
    origenes: Mapping[str, Indices],
    sedes: Mapping[int, int | None],
    probabilidades: ProbabilidadesCruce,
    rng: np.random.Generator,
) -> LlaveSimulada:
    """Juega la llave en orden.

    `origenes` resuelve "1A", "2B" y los cupos de terceros ("74b") a arrays de
    equipos por simulacion; "W74" sale de los ganadores ya simulados. `sedes`
    da, por cruce, el indice del equipo anfitrion o None.

    Raises:
        KeyError: si un origen no esta resuelto.
    """
    jugadores: dict[int, tuple[Indices, Indices]] = {}
    ganadores: dict[int, Indices] = {}
    for cruce in llave:
        lados = []
        for lado, origen in (("a", cruce.origen_a), ("b", cruce.origen_b)):
            if origen.startswith("W"):
                lados.append(ganadores[int(origen[1:])])
            elif origen.startswith("3"):
                lados.append(origenes[f"{cruce.id}{lado}"])
            else:
                lados.append(origenes[origen])
        a, b = lados
        p = probabilidades.neutral[a, b]
        anfitrion = sedes.get(cruce.id)
        if anfitrion is not None:
            fila = probabilidades.como_local[anfitrion]
            p = np.where(a == anfitrion, fila[b], p)
            p = np.where(b == anfitrion, 1.0 - fila[a], p)
        u = rng.random(a.shape[0])
        jugadores[cruce.id] = (a, b)
        ganadores[cruce.id] = np.where(u < p, a, b)
    return LlaveSimulada(jugadores=jugadores, ganadores=ganadores)
