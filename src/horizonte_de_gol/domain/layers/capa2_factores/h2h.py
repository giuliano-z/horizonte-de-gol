"""Factor "historial Head-to-Head". RF-006."""

from horizonte_de_gol.domain.entities import ContextoPrediccion, DeltaLogit
from horizonte_de_gol.domain.layers.capa2_factores.registry import registrar_factor


@registrar_factor
class FactorH2H:
    """Historial de hasta M=10 enfrentamientos directos (RF-006)."""

    nombre = "h2h"

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        """TODO RF-006.

        <=2 enfrentamientos -> delta=0 (evidencia insuficiente); si no,
        delta proporcional al porcentaje de victorias en los ultimos M.
        """
        raise NotImplementedError
