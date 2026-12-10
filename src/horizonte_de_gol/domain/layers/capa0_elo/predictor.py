"""Capa 0 - prediccion G/E/P basada en Elo + Davidson. RF-002. Implementa CapaPredictiva.

Modelo de Davidson simplificado:
    P(E) = 2 * d * sqrt(E_A * E_B)
    P(G) = E_A - P(E) / 2
    P(P) = E_B - P(E) / 2

Con diferencias de rating muy grandes (> ~400) P(G) o P(P) pueden dar
negativas: se aplica clamp a 0 y se renormaliza. Es parte del modelo, no un
error, y la calibracion cuenta cuantas veces ocurre (spec RF-002, N6).
"""

import math

import numpy as np
import numpy.typing as npt

from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    ParametrosCapa0,
    PrediccionWDL,
    TipoSede,
)
from horizonte_de_gol.domain.layers.capa0_elo._formulas import expected_score

_TOLERANCIA_INVARIANTE = 1e-6

ArrayF = npt.NDArray[np.float64]


def davidson_vectorizado(
    e_a: ArrayF, d: float
) -> tuple[ArrayF, ArrayF, ArrayF, npt.NDArray[np.bool_]]:
    """Davidson con clamp + renormalizacion sobre un vector de expected scores.

    Devuelve (p_g, p_e, p_p, fue_clampeado). Lo usan la prediccion puntual y
    la calibracion de d, que evalua decenas de miles de partidos por iteracion.
    """
    e_b = 1.0 - e_a
    p_e = 2.0 * d * np.sqrt(e_a * e_b)
    p_g_raw = e_a - p_e / 2.0
    p_p_raw = e_b - p_e / 2.0
    clamp = (p_g_raw < 0.0) | (p_p_raw < 0.0)
    p_g = np.maximum(p_g_raw, 0.0)
    p_p = np.maximum(p_p_raw, 0.0)
    total = p_g + p_e + p_p
    return p_g / total, p_e / total, p_p / total, clamp


def predecir_con_diagnostico(
    rating_a: float,
    rating_b: float,
    *,
    ventaja: float,
    d: float,
) -> tuple[PrediccionWDL, bool]:
    """Predice G/E/P para A (local) vs B e indica si hubo clamp.

    Args:
        rating_a: rating Elo del equipo A (el listado primero).
        rating_b: rating Elo del equipo B.
        ventaja: puntos Elo sumados a A solo para el expected score
            (ventaja de local si A juega en casa, 0 en neutral).
        d: propension al empate, en (0, 1).

    Raises:
        ValueError: si d no esta en (0, 1) o algun rating es <= 0 o no finito.
        RuntimeError: si la suma post-renormalizacion no da 1 (seria un bug).
    """
    if not 0.0 < d < 1.0:
        raise ValueError(f"d debe estar en (0, 1), recibido {d!r}")
    for nombre, rating in (("rating_a", rating_a), ("rating_b", rating_b)):
        if not math.isfinite(rating) or rating <= 0:
            raise ValueError(f"{nombre} debe ser finito y > 0, recibido {rating!r}")

    e_a, _ = expected_score(rating_a, rating_b, ventaja)
    p_g, p_e, p_p, clamp = davidson_vectorizado(np.array([e_a]), d)
    g, e, p = float(p_g[0]), float(p_e[0]), float(p_p[0])

    suma = g + e + p
    if abs(suma - 1.0) >= _TOLERANCIA_INVARIANTE:
        raise RuntimeError(
            f"Invariante de suma fallo post-renormalizacion: {g} + {e} + {p} = {suma}"
        )
    return PrediccionWDL(p_w=g, p_d=e, p_l=p), bool(clamp[0])


def predecir(rating_a: float, rating_b: float, *, ventaja: float, d: float) -> PrediccionWDL:
    """Como predecir_con_diagnostico, sin el flag de clamp."""
    prediccion, _ = predecir_con_diagnostico(rating_a, rating_b, ventaja=ventaja, d=d)
    return prediccion


def ventaja_por_sede(tipo_sede: TipoSede, ventaja_local: float) -> float:
    """Puntos Elo que se suman al equipo listado primero segun la sede.

    LOCAL: juega en casa (+ventaja). NEUTRAL: 0. VISITANTE: el equipo listado
    primero juega en casa del rival (-ventaja).
    """
    if tipo_sede is TipoSede.LOCAL:
        return ventaja_local
    if tipo_sede is TipoSede.VISITANTE:
        return -ventaja_local
    return 0.0


class Capa0Predictor:
    """Predictor de Capa 0 (Elo + Davidson). Implementa CapaPredictiva (ADR-002).

    Exige los parametros entrenados en el constructor: sin ratings ni d
    calibrado no hay prediccion posible (ADR-006, constitucion §2).
    """

    def __init__(self, parametros: ParametrosCapa0) -> None:
        self._parametros = parametros

    @property
    def parametros(self) -> ParametrosCapa0:
        return self._parametros

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        partido = contexto.partido
        return predecir(
            self._parametros.rating_de(partido.equipo_local),
            self._parametros.rating_de(partido.equipo_visitante),
            ventaja=ventaja_por_sede(partido.tipo_sede, self._parametros.ventaja_local),
            d=self._parametros.d,
        )
