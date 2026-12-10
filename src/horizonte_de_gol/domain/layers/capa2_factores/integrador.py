"""IntegradorCapa2 - Decorator que combina P_base con los deltas de Capa 2.

RF-009. ADR-002 S2, ADR-008.
"""

import math
from collections.abc import Sequence

from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    ContribucionFactor,
    DeltaLogit,
    PrediccionWDL,
)
from horizonte_de_gol.domain.interfaces import CapaPredictiva, FactorCapa2


def _softmax_desde_empate(logit_w: float, logit_l: float) -> tuple[float, float, float]:
    """Probabilidades a partir de logits con el empate como referencia (logit 0)."""
    tope = max(logit_w, logit_l, 0.0)
    e_w = math.exp(logit_w - tope)
    e_d = math.exp(-tope)
    e_l = math.exp(logit_l - tope)
    total = e_w + e_d + e_l
    return e_w / total, e_d / total, e_l / total


def _logits_base(base: PrediccionWDL) -> tuple[float, float]:
    """log(P(G)/P(E)) y log(P(P)/P(E)); P(G) o P(P) = 0 dan -inf (se respeta el 0)."""
    if base.p_d <= 0.0:
        raise ValueError(
            "P_base(E) = 0: no se pueden armar logits con el empate como referencia (RF-009)."
        )
    logit_w = math.log(base.p_w / base.p_d) if base.p_w > 0 else -math.inf
    logit_l = math.log(base.p_l / base.p_d) if base.p_l > 0 else -math.inf
    return logit_w, logit_l


def integrar(base: PrediccionWDL, deltas: Sequence[DeltaLogit]) -> PrediccionWDL:
    """Suma los deltas aplicados a los logits de la base y vuelve a probabilidades.

    Sin deltas aplicados (o todos en 0) devuelve exactamente P_base (RF-009).
    El desglose tiene una entrada por factor, aplicado o no, con el cambio de
    probabilidad que produciria ese factor solo.
    """
    nombres = [d.nombre_factor for d in deltas]
    if len(set(nombres)) != len(nombres):
        raise ValueError(f"Factores repetidos en la integracion: {nombres}")
    logit_w, logit_l = _logits_base(base)
    aplicados = [d for d in deltas if d.aplicado]
    desglose: dict[str, ContribucionFactor] = {}
    for delta in deltas:
        if delta.aplicado:
            p_w, p_d, p_l = _softmax_desde_empate(logit_w + delta.delta_w, logit_l + delta.delta_l)
        else:
            p_w, p_d, p_l = base.p_w, base.p_d, base.p_l
        desglose[delta.nombre_factor] = ContribucionFactor(
            delta=delta,
            cambio_p_w=p_w - base.p_w,
            cambio_p_d=p_d - base.p_d,
            cambio_p_l=p_l - base.p_l,
        )

    if all(d.delta_w == 0.0 and d.delta_l == 0.0 for d in aplicados):
        return PrediccionWDL(p_w=base.p_w, p_d=base.p_d, p_l=base.p_l, desglose=desglose)

    p_w, p_d, p_l = _softmax_desde_empate(
        logit_w + sum(d.delta_w for d in aplicados),
        logit_l + sum(d.delta_l for d in aplicados),
    )
    return PrediccionWDL(p_w=p_w, p_d=p_d, p_l=p_l, desglose=desglose)


class IntegradorCapa2:
    """Decora un CapaPredictiva (P_base) con una lista de FactorCapa2 activos.

    Implementa CapaPredictiva: predictor_final puede ser un IntegradorCapa2
    o, si nivel_maximo_capa < 2, directamente el P_base (ADR-002 S2).
    """

    def __init__(self, p_base: CapaPredictiva, factores: list[FactorCapa2]) -> None:
        self._p_base = p_base
        self._factores = factores

    @property
    def p_base(self) -> CapaPredictiva:
        return self._p_base

    @property
    def factores(self) -> tuple[FactorCapa2, ...]:
        return tuple(self._factores)

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        base = self._p_base.predecir(contexto)
        return integrar(base, [f.calcular_delta(contexto) for f in self._factores])
