"""Factor "valor de plantel / lesiones" (Transfermarkt). RF-008 - Should Have."""

from horizonte_de_gol.domain.entities import ContextoPrediccion, DeltaLogit
from horizonte_de_gol.domain.layers.capa2_factores.registry import registrar_factor


@registrar_factor
class FactorPlantel:
    """Diferencia de valor de plantel disponible (RF-008).

    Si la fuente de datos (Transfermarkt) no esta configurada, devuelve
    DeltaLogit(aplicado=False) sin error - este es el criterio de aceptacion
    explicito de RF-008, no un caso de error.
    """

    nombre = "plantel"

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        """TODO RF-008.

        Requiere infraestructura de scraping/API no configurada al momento
        de F2 (SRS S6). Hasta que exista esa infraestructura, siempre
        no-aplicado.
        """
        return DeltaLogit(nombre_factor=self.nombre, delta_w=0.0, delta_l=0.0, aplicado=False)
