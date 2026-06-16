"""SimuladorTorneo - Protocol para Capa 3 (Monte Carlo). RF-010/011/012.

TODO (F3): la firma final depende del formato de fixture/torneo, todavia
sin definir (SRS S6). Placeholder deliberado (Axioma 3).
"""

from typing import Protocol

import numpy as np

from horizonte_de_gol.domain.entities import PrediccionWDL, ProbabilidadesEquipo


class SimuladorTorneo(Protocol):
    """Simula un torneo a partir de las PrediccionWDL de cada partido del fixture."""

    def simular(
        self,
        predicciones_por_partido: dict[str, PrediccionWDL],
        rng: np.random.Generator,
        n_simulaciones: int,
    ) -> list[ProbabilidadesEquipo]:
        ...
