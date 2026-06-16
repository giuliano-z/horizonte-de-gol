"""Factor "descanso/fatiga". RF-007."""

from horizonte_de_gol.domain.entities import ContextoPrediccion, DeltaLogit
from horizonte_de_gol.domain.layers.capa2_factores.registry import registrar_factor


@registrar_factor
class FactorDescanso:
    """Diferencia de dias de descanso entre ambos equipos, con techo en 7 dias (RF-007)."""

    nombre = "descanso"

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        """TODO RF-007.

        Funcion lineal con techo: la ventaja crece linealmente hasta una
        diferencia de 7 dias; mas alla del techo, el delta queda constante.
        """
        raise NotImplementedError
