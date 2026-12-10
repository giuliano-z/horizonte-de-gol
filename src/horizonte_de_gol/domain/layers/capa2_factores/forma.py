"""Factor "forma reciente". RF-005."""

from collections.abc import Sequence

from horizonte_de_gol.domain.entities import (
    ConfiguracionCapa2,
    ContextoPrediccion,
    DeltaLogit,
    Equipo,
    Partido,
)
from horizonte_de_gol.domain.layers.capa2_factores._comun import (
    delta_desde_valor,
    resultado_para,
)
from horizonte_de_gol.domain.layers.capa2_factores.registry import registrar_factor


def forma_de(equipo: Equipo, previos: Sequence[Partido], n: int) -> float:
    """Forma en [-1, +1]: victoria +1, empate 0, derrota -1 en los ultimos n partidos.

    `previos` va en orden cronologico. Pesos lineales por recencia: el mas
    reciente pesa n, el mas viejo 1. Sin partidos previos, 0 (RF-005).
    """
    ultimos = list(previos)[-n:]
    if not ultimos:
        return 0.0
    pesos = range(1, len(ultimos) + 1)
    total = sum(
        p * resultado_para(equipo, partido) for p, partido in zip(pesos, ultimos, strict=True)
    )
    return total / sum(pesos)


@registrar_factor("forma")
class FactorForma:
    """Diferencia de forma reciente local - visitante, en [-2, +2] (RF-005)."""

    nombre = "forma"

    def __init__(self, config: ConfiguracionCapa2, coeficiente: float) -> None:
        self._n = config.n_forma
        self._coeficiente = coeficiente

    def valor(self, contexto: ContextoPrediccion) -> float | None:
        partido = contexto.partido
        return forma_de(partido.equipo_local, contexto.historico_local, self._n) - forma_de(
            partido.equipo_visitante, contexto.historico_visitante, self._n
        )

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        return delta_desde_valor(self.nombre, self._coeficiente, self.valor(contexto))
