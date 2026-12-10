"""Metricas de backtesting: accuracy, Brier Score y Log-Loss multiclase (G/E/P). RF-014."""

import math
from collections.abc import Sequence

from horizonte_de_gol.domain.entities import PrediccionWDL

RESULTADOS = ("W", "D", "L")
"""Resultado real desde el punto de vista del local: gana (W), empata (D) o pierde (L)."""

P_MINIMA = 1e-15
"""Piso para log(p): una probabilidad 0 en el resultado real cuesta ~34,5 y no infinito."""


def _validar(predicciones: Sequence[PrediccionWDL], resultados: Sequence[str]) -> None:
    if not predicciones:
        raise ValueError("No hay partidos para evaluar.")
    if len(predicciones) != len(resultados):
        raise ValueError(f"{len(predicciones)} predicciones para {len(resultados)} resultados.")
    invalidos = set(resultados) - set(RESULTADOS)
    if invalidos:
        raise ValueError(f"Resultados invalidos: {sorted(invalidos)} (validos: W, D, L).")


def _vector(prediccion: PrediccionWDL) -> tuple[float, float, float]:
    return prediccion.p_w, prediccion.p_d, prediccion.p_l


def accuracy(predicciones: Sequence[PrediccionWDL], resultados: Sequence[str]) -> float:
    """Proporcion de partidos donde el resultado mas probable fue el real.

    Un empate de probabilidades se resuelve en el orden G, E, P.
    """
    _validar(predicciones, resultados)
    aciertos = 0
    for prediccion, real in zip(predicciones, resultados, strict=True):
        vector = _vector(prediccion)
        aciertos += RESULTADOS[vector.index(max(vector))] == real
    return aciertos / len(predicciones)


def brier_score(predicciones: Sequence[PrediccionWDL], resultados: Sequence[str]) -> float:
    """Brier multiclase: promedio de sum_k (p_k - o_k)^2. 0 es perfecto, 2 el peor posible."""
    _validar(predicciones, resultados)
    total = 0.0
    for prediccion, real in zip(predicciones, resultados, strict=True):
        total += sum(
            (p - (r == real)) ** 2 for p, r in zip(_vector(prediccion), RESULTADOS, strict=True)
        )
    return total / len(predicciones)


def log_loss(predicciones: Sequence[PrediccionWDL], resultados: Sequence[str]) -> float:
    """Promedio de -ln(p del resultado real), con piso P_MINIMA."""
    _validar(predicciones, resultados)
    total = 0.0
    for prediccion, real in zip(predicciones, resultados, strict=True):
        p = _vector(prediccion)[RESULTADOS.index(real)]
        total -= math.log(max(p, P_MINIMA))
    return total / len(predicciones)
