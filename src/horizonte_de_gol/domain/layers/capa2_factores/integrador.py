"""IntegradorCapa2 - Decorator que combina P_base con los deltas de Capa 2.

RF-009. ADR-002 S2.
"""

from horizonte_de_gol.domain.entities import ContextoPrediccion, PrediccionWDL
from horizonte_de_gol.domain.interfaces import CapaPredictiva, FactorCapa2


class IntegradorCapa2:
    """Decora un CapaPredictiva (P_base) con una lista de FactorCapa2 activos.

    Implementa CapaPredictiva: predictor_final puede ser un IntegradorCapa2
    o, si nivel_maximo_capa < 2, directamente el P_base (ADR-002 S2).
    """

    def __init__(self, p_base: CapaPredictiva, factores: list[FactorCapa2]) -> None:
        self._p_base = p_base
        self._factores = factores

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        """TODO RF-009.

        (1) Convertir P_base a logits multinomiales con el empate como
        categoria de referencia. (2) Sumar los DeltaLogit de cada factor
        activo (ignorar los que tengan aplicado=False, ej. RF-008 sin
        Transfermarkt). (3) Reconvertir a probabilidades via softmax.
        (4) Poblar PrediccionWDL.desglose con la contribucion de cada factor.
        """
        raise NotImplementedError
