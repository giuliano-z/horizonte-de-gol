"""FactorCapa2 - Protocol para los factores de Capa 2 (RF-005/006/007/008).

Cada factor se registra contra domain/layers/capa2_factores/registry.py
(ADR-002 S3). Implementar este Protocol no requiere herencia (structural
typing) - reduce el acoplamiento entre cada factor y el resto del sistema.
"""

from typing import Protocol

from horizonte_de_gol.domain.entities import ContextoPrediccion, DeltaLogit


class FactorCapa2(Protocol):
    """Un factor que aporta un DeltaLogit independiente sobre P_base."""

    nombre: str

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        ...
