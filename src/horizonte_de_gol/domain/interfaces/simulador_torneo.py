"""SimuladorTorneo - Protocol para Capa 3 (Monte Carlo). RF-010/011/012, ADR-009."""

from typing import Protocol

from horizonte_de_gol.domain.entities import ResultadoTorneo


class SimuladorTorneo(Protocol):
    """Simula un torneo ya armado (definicion + modelo) N veces con un seed."""

    def simular(self, n_simulaciones: int, seed: int) -> ResultadoTorneo: ...
