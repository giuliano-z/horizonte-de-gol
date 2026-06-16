"""Capa 3 - simulacion Monte Carlo de fase de grupos. RF-010."""

import numpy as np

from horizonte_de_gol.domain.entities import PrediccionWDL


def simular_grupo(
    predicciones: dict[tuple[str, str], PrediccionWDL],
    rng: np.random.Generator,
    n_simulaciones: int,
) -> dict[str, dict[str, float]]:
    """TODO RF-010.

    Simular `n_simulaciones` veces la fase de grupos usando `rng`
    (numpy.random.Generator, RNF-003) y devolver, por equipo,
    P(1ro)/P(2do)/P(3ro)/P(4to) y P(clasifica) segun el criterio configurado.
    """
    raise NotImplementedError
