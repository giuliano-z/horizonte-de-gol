"""Capa 0 - prediccion W/D/L basada en Elo. RF-002. Implementa CapaPredictiva.

Modelo Davidson simplificado con clamp + renormalizacion para mismatches
extremos. El clamp es parte del modelo, no un error: diferencias Elo grandes
(> ~400) pueden generar probabilidades raw negativas, que se corrigen por
renormalizacion.
"""

import math
from typing import Literal

from horizonte_de_gol.domain.entities import ContextoPrediccion, PrediccionWDL
from horizonte_de_gol.domain.layers.capa0_elo._formulas import expected_score

TipoSede = Literal["local-visitante", "neutral"]


class Capa0Predictor:
    """Predictor de Capa 0 (Elo + Davidson). Implementa CapaPredictiva.

    Esta clase es un adapter sobre la funcion pura `predecir()`. Toma `d` y los
    ratings en el constructor (cargados una vez del JSON) y expone la interfaz
    `predecir(contexto)` que consume el PipelineBuilder.
    """

    def __init__(self, ratings: dict[str, float] | None = None, d: float = 0.3) -> None:
        if not 0.0 < d < 1.0:
            raise ValueError(f"d debe estar en (0, 1), recibido {d}")
        self._ratings = ratings or {}
        self._d = d

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        rating_a = self._ratings.get(contexto.partido.equipo_local.nombre, 1500.0)
        rating_b = self._ratings.get(contexto.partido.equipo_visitante.nombre, 1500.0)
        tipo_sede: TipoSede = (
            "neutral" if contexto.partido.tipo_sede.name == "NEUTRAL"
            else "local-visitante"
        )
        return predecir(rating_a, rating_b, tipo_sede, self._d)


def predecir(
    rating_a: float,
    rating_b: float,
    tipo_sede: TipoSede,
    d: float,
) -> PrediccionWDL:
    """Predice P(W)/P(D)/P(L) usando modelo Davidson simplificado.

    Args:
        rating_a: rating Elo del equipo A (local si sede=local-visitante).
        rating_b: rating Elo del equipo B (visitante).
        tipo_sede: "local-visitante" (ventaja +100 a A) o "neutral".
        d: parametro de draw propensity, calibrado sobre training set.
            Debe estar en (0, 1).

    Returns:
        PrediccionWDL con p_local (A), p_empate, p_visitante (B).

    Raises:
        ValueError: si d no esta en (0, 1) o ratings <= 0.
        RuntimeError: si el invariante de suma falla post-renormalizacion
            (esto seria un bug).

    Nota sobre el clamp:
        El modelo Davidson simplificado puede producir P_A_raw o P_B_raw
        negativos cuando un equipo es muy favorito (diferencia Elo > ~400).
        En lugar de lanzar error, se clamp a 0 y renormaliza. Esto es
        parte del modelo, no un caso excepcional.
    """
    if not 0.0 < d < 1.0:
        raise ValueError(f"d debe estar en (0, 1), recibido {d!r}")
    if rating_a <= 0 or rating_b <= 0:
        raise ValueError(
            f"ratings deben ser > 0, recibidos rating_a={rating_a!r}, "
            f"rating_b={rating_b!r}"
        )

    # 1. Ajuste de sede
    ventaja = 100.0 if tipo_sede == "local-visitante" else 0.0

    # 2. Expected scores Elo
    E_A, E_B = expected_score(rating_a, rating_b, ventaja)

    # 3. Probabilidad de empate (Davidson simplificado)
    P_D = 2.0 * d * math.sqrt(E_A * E_B)

    # 4. Probabilidades de victoria raw
    P_A_raw = E_A - P_D / 2.0
    P_B_raw = E_B - P_D / 2.0

    # 5. Clamp + renormalizacion (parte del modelo)
    P_A = max(0.0, P_A_raw)
    P_B = max(0.0, P_B_raw)
    P_D_clamped = max(0.0, P_D)
    total = P_A + P_D_clamped + P_B
    P_A, P_D_clamped, P_B = P_A / total, P_D_clamped / total, P_B / total

    # 6. Invariante de fiabilidad
    suma = P_A + P_D_clamped + P_B
    if abs(suma - 1.0) >= 1e-6:
        raise RuntimeError(
            f"Invariante de suma fallo post-renormalizacion: "
            f"{P_A} + {P_D_clamped} + {P_B} = {suma} (esperado 1.0)"
        )

    # 7. Retornar PrediccionWDL
    return PrediccionWDL(p_w=P_A, p_d=P_D_clamped, p_l=P_B)


def predecir_con_diagnostico(
    rating_a: float,
    rating_b: float,
    tipo_sede: TipoSede,
    d: float,
) -> tuple[PrediccionWDL, bool]:
    """Como predecir(), pero ademas indica si hubo clamp en esta prediccion.

    Devuelve (PrediccionWDL, fue_clampeado: bool).
    Solo usado internamente por CalibradorElo para el conteo de clamps.
    """
    if not 0.0 < d < 1.0:
        raise ValueError(f"d debe estar en (0, 1), recibido {d!r}")
    if rating_a <= 0 or rating_b <= 0:
        raise ValueError(
            f"ratings deben ser > 0, recibidos rating_a={rating_a!r}, "
            f"rating_b={rating_b!r}"
        )

    ventaja = 100.0 if tipo_sede == "local-visitante" else 0.0
    E_A, E_B = expected_score(rating_a, rating_b, ventaja)
    P_D = 2.0 * d * math.sqrt(E_A * E_B)
    P_A_raw = E_A - P_D / 2.0
    P_B_raw = E_B - P_D / 2.0

    fue_clampeado = P_A_raw < 0.0 or P_B_raw < 0.0 or P_D < 0.0

    P_A = max(0.0, P_A_raw)
    P_B = max(0.0, P_B_raw)
    P_D_clamped = max(0.0, P_D)
    total = P_A + P_D_clamped + P_B
    P_A, P_D_clamped, P_B = P_A / total, P_D_clamped / total, P_B / total

    suma = P_A + P_D_clamped + P_B
    if abs(suma - 1.0) >= 1e-6:
        raise RuntimeError(
            f"Invariante de suma fallo post-renormalizacion: "
            f"{P_A} + {P_D_clamped} + {P_B} = {suma} (esperado 1.0)"
        )

    return PrediccionWDL(p_w=P_A, p_d=P_D_clamped, p_l=P_B), fue_clampeado
