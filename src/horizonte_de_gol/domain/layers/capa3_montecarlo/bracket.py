"""Capa 3 - simulacion Monte Carlo de fase eliminatoria (bracket). RF-011."""

import numpy as np

from horizonte_de_gol.domain.entities import PrediccionWDL


def simular_bracket(
    predicciones: dict[tuple[str, str], PrediccionWDL],
    rng: np.random.Generator,
    n_simulaciones: int,
) -> dict[str, dict[str, float]]:
    """TODO RF-011.

    Simular el bracket con `rng` (RNF-003) y devolver, por equipo,
    P(llega a cada ronda) hasta P(campeon).
    """
    raise NotImplementedError
