"""PrediccionWDL y MatrizGoles - salidas de las capas predictivas. RF-002/004/009."""

from dataclasses import dataclass, field

import numpy as np

from horizonte_de_gol.domain.entities.delta_logit import ContribucionFactor

_TOLERANCIA_SUMA = 1e-3


@dataclass(frozen=True)
class PrediccionWDL:
    """Distribucion de probabilidad W/D/L.

    Invariante (RF-002/004/009): p_w + p_d + p_l == 1.0 (+-0.001), cada
    componente en [0, 1]. Se valida en __post_init__ para que un valor
    invalido falle en el momento en que se construye, no mas adelante.
    """

    p_w: float
    p_d: float
    p_l: float
    desglose: dict[str, ContribucionFactor] = field(default_factory=dict)
    """Contribucion de cada factor activo de Capa 2 (RF-009). Vacio si Capa 2 esta inactiva."""

    def __post_init__(self) -> None:
        for nombre, valor in (("p_w", self.p_w), ("p_d", self.p_d), ("p_l", self.p_l)):
            if not 0.0 <= valor <= 1.0:
                raise ValueError(f"{nombre}={valor!r} fuera de [0, 1]")
        total = self.p_w + self.p_d + self.p_l
        if abs(total - 1.0) >= _TOLERANCIA_SUMA:
            raise ValueError(f"P(W)+P(D)+P(L) debe ser 1.0 (+-0.001), fue {total!r}")


@dataclass(frozen=True)
class MatrizGoles:
    """Matriz P(goles_local=i, goles_visitante=j) para i,j en [0,8]. RF-004."""

    matriz: np.ndarray  # shape (9, 9), suma == 1.0 (+-0.001)
    baja_confianza: bool = False
    """True si alguno de los dos equipos fue estimado con <5 partidos (RF-003)."""

    @property
    def marcador_mas_probable(self) -> tuple[int, int]:
        i, j = np.unravel_index(np.argmax(self.matriz), self.matriz.shape)
        return int(i), int(j)
