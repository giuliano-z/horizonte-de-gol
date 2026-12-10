"""Salidas de Capa 3 (Monte Carlo de torneo). RF-010/011/012, ADR-009."""

from dataclasses import dataclass
from itertools import pairwise

from horizonte_de_gol.domain.entities.equipo import Equipo

COLUMNAS_RESUMEN = (
    "p_clasifica",
    "p_mejor_tercero",
    "p_octavos",
    "p_cuartos",
    "p_semis",
    "p_final",
    "p_campeon",
)
"""Columnas por las que se puede ordenar el resumen (RF-012)."""


@dataclass(frozen=True)
class ProbabilidadesEquipo:
    """Resumen agregado de un equipo sobre todas las simulaciones (RF-010/012).

    `p_posicion[k]` es P(terminar en el puesto k+1 de su grupo). Las rondas
    que el torneo no juega (por ejemplo octavos en un torneo que arranca en
    cuartos) valen lo mismo que `p_clasifica`: "llegar a esa instancia o mas".
    """

    equipo: Equipo
    grupo: str
    p_posicion: tuple[float, ...]
    p_mejor_tercero: float
    p_clasifica: float
    p_octavos: float
    p_cuartos: float
    p_semis: float
    p_final: float
    p_campeon: float

    def __post_init__(self) -> None:
        valores = (
            *self.p_posicion,
            self.p_mejor_tercero,
            self.p_clasifica,
            self.p_octavos,
            self.p_cuartos,
            self.p_semis,
            self.p_final,
            self.p_campeon,
        )
        if any(not 0.0 <= v <= 1.0 for v in valores):
            raise ValueError(f"Probabilidad fuera de [0, 1] para {self.equipo.nombre}.")
        escalones = (
            self.p_clasifica,
            self.p_octavos,
            self.p_cuartos,
            self.p_semis,
            self.p_final,
            self.p_campeon,
        )
        if any(a < b for a, b in pairwise(escalones)):
            raise ValueError(
                f"Las probabilidades por ronda de {self.equipo.nombre} tienen que ser "
                "no crecientes (no se llega a una ronda sin pasar la anterior)."
            )


@dataclass(frozen=True)
class FinalProbable:
    """Una final y la proporcion de simulaciones en que se jugo (sin importar el orden)."""

    equipo_a: Equipo
    equipo_b: Equipo
    probabilidad: float


@dataclass(frozen=True)
class ResultadoTorneo:
    """Resultado de `n_simulaciones` del torneo con un seed dado (RF-012, RNF-003)."""

    torneo: str
    n_simulaciones: int
    seed: int
    equipos: tuple[ProbabilidadesEquipo, ...]
    finales_frecuentes: tuple[FinalProbable, ...]
