"""FactorCapa2 - Protocol para los factores de Capa 2 (RF-005/006/007/008).

Cada factor se registra contra domain/layers/capa2_factores/registry.py
(ADR-002 S3). Implementar este Protocol no requiere herencia (structural
typing) - reduce el acoplamiento entre cada factor y el resto del sistema.

ADR-008: cada factor calcula un valor antisimetrico x (cambiar local por
visitante cambia el signo) y lo traduce a delta_w = c*x, delta_l = -c*x con
su coeficiente calibrado c.
"""

from typing import Protocol

from horizonte_de_gol.domain.entities import ContextoPrediccion, DeltaLogit


class FactorCapa2(Protocol):
    """Un factor que aporta un DeltaLogit independiente sobre P_base."""

    nombre: str

    def valor(self, contexto: ContextoPrediccion) -> float | None:
        """Valor x del factor para el partido; None si no se puede aplicar."""
        ...

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit: ...
