"""Factor "descanso/fatiga". RF-007."""

from horizonte_de_gol.domain.entities import ConfiguracionCapa2, ContextoPrediccion, DeltaLogit
from horizonte_de_gol.domain.layers.capa2_factores._comun import delta_desde_valor
from horizonte_de_gol.domain.layers.capa2_factores.registry import registrar_factor


@registrar_factor("descanso")
class FactorDescanso:
    """Diferencia de dias de descanso, lineal con techo en 7 dias (RF-007), en [-1, +1].

    Cada equipo cuenta como maximo `tope_descanso_dias` (10) de descanso: entre
    selecciones es normal pasar meses sin jugar y eso no es ventaja de
    descanso (ADR-008). Si alguno no tiene partido previo, el descanso es
    neutro (valor 0).
    """

    nombre = "descanso"

    def __init__(self, config: ConfiguracionCapa2, coeficiente: float) -> None:
        self._techo = config.techo_descanso_dias
        self._tope = config.tope_descanso_dias
        self._coeficiente = coeficiente

    def dias_de_descanso(self, contexto: ContextoPrediccion) -> tuple[int, int] | None:
        if not contexto.historico_local or not contexto.historico_visitante:
            return None
        fecha = contexto.partido.fecha
        return (
            (fecha - contexto.historico_local[-1].fecha).days,
            (fecha - contexto.historico_visitante[-1].fecha).days,
        )

    def valor(self, contexto: ContextoPrediccion) -> float | None:
        dias = self.dias_de_descanso(contexto)
        if dias is None:
            return 0.0
        local, visitante = (min(d, self._tope) for d in dias)
        diferencia = max(-self._techo, min(self._techo, local - visitante))
        return diferencia / self._techo

    def calcular_delta(self, contexto: ContextoPrediccion) -> DeltaLogit:
        return delta_desde_valor(self.nombre, self._coeficiente, self.valor(contexto))
