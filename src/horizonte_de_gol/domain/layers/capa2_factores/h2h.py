"""Factor "historial Head-to-Head". RF-006."""

from horizonte_de_gol.domain.entities import ConfiguracionCapa2, ContextoPrediccion, DeltaLogit
from horizonte_de_gol.domain.layers.capa2_factores._comun import (
    delta_desde_valor,
    resultado_para,
)
from horizonte_de_gol.domain.layers.capa2_factores.registry import registrar_factor


@registrar_factor("h2h")
class FactorH2H:
    """(victorias local - victorias visitante) / n en los ultimos M <= 10 cruces (RF-006).

    Con menos de `min_h2h` (3) enfrentamientos el valor es 0: evidencia
    insuficiente, el factor se aplica pero no mueve nada.
    """

    nombre = "h2h"

    def __init__(self, config: ConfiguracionCapa2, coeficiente: float) -> None:
        self._m = config.m_h2h
        self._minimo = config.min_h2h
        self._coeficiente = coeficiente

    def valor(self, contexto: ContextoPrediccion) -> float | None:
        cruces = list(contexto.historico_h2h)[-self._m :]
        if len(cruces) < self._minimo:
            return 0.0
        local = contexto.partido.equipo_local
        balance = sum(resultado_para(local, partido) for partido in cruces)
        return balance / len(cruces)

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        return delta_desde_valor(self.nombre, self._coeficiente, self.valor(contexto))
