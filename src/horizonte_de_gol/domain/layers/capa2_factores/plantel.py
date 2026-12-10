"""Factor "valor de plantel / lesiones" (Transfermarkt). RF-008 - Should Have."""

from horizonte_de_gol.domain.entities import ConfiguracionCapa2, ContextoPrediccion, DeltaLogit
from horizonte_de_gol.domain.layers.capa2_factores._comun import delta_desde_valor
from horizonte_de_gol.domain.layers.capa2_factores.registry import registrar_factor


@registrar_factor("plantel")
class FactorPlantel:
    """Diferencia de valor de plantel disponible (RF-008).

    Sin fuente de datos (Transfermarkt fuera del MVP) devuelve
    DeltaLogit(aplicado=False) sin error: es el criterio de aceptacion
    explicito de RF-008, y el desglose lo muestra como no aplicado.
    """

    nombre = "plantel"

    def __init__(self, config: ConfiguracionCapa2, coeficiente: float) -> None:
        self._coeficiente = coeficiente

    def valor(self, contexto: ContextoPrediccion) -> float | None:
        return None

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        return delta_desde_valor(self.nombre, self._coeficiente, self.valor(contexto))
