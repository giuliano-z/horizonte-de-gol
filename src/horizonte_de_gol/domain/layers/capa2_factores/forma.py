"""Factor "forma reciente". RF-005."""

from horizonte_de_gol.domain.entities import ContextoPrediccion, DeltaLogit
from horizonte_de_gol.domain.layers.capa2_factores.registry import registrar_factor


@registrar_factor
class FactorForma:
    """Forma de los ultimos N=5 partidos (RF-005), ponderada por recencia."""

    nombre = "forma"

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        """TODO RF-005.

        Victoria=+1 / empate=0 / derrota=-1, ponderado por recencia,
        mapeado a (delta_w, delta_l). Sin partidos previos -> delta=0.
        """
        raise NotImplementedError
