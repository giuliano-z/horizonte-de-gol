"""Tanda de penales por pateador (RF-022).

Cada pateador convierte con su historial suavizado hacia un promedio (promedio
bayesiano): con pocos tiros queda cerca del promedio, con muchos manda su registro.
La tanda se calcula exacta: cinco tiros por lado independientes y, si empatan,
muerte subita con la misma probabilidad para los dos (una moneda).
"""

from collections.abc import Sequence

PROMEDIO_CONVERSION = 0.75
"""Conversion de referencia de un penal en una tanda."""

PESO_PRIOR = 10.0
"""Cuantos penales 'ficticios' al promedio se suman al registro de cada pateador."""

TIROS_POR_LADO = 5


def conversion_suavizada(convertidos: int, pateados: int) -> float:
    """(convertidos + promedio * peso) / (pateados + peso).

    Raises:
        ValueError: si los numeros no tienen sentido (negativos o mas goles que tiros).
    """
    if pateados < 0 or convertidos < 0 or convertidos > pateados:
        raise ValueError(f"registro de penales invalido: {convertidos}/{pateados}")
    return (convertidos + PROMEDIO_CONVERSION * PESO_PRIOR) / (pateados + PESO_PRIOR)


def _distribucion_goles(probs: Sequence[float]) -> list[float]:
    dist = [1.0]
    for p in probs:
        nueva = [0.0] * (len(dist) + 1)
        for k, q in enumerate(dist):
            nueva[k] += q * (1.0 - p)
            nueva[k + 1] += q * p
        dist = nueva
    return dist


def prob_gana_tanda(a: Sequence[float], b: Sequence[float]) -> float:
    """Probabilidad de que el lado A gane la tanda.

    Raises:
        ValueError: si un lado no tiene exactamente cinco pateadores o una
            probabilidad cae fuera de (0, 1).
    """
    for lado in (a, b):
        if len(lado) != TIROS_POR_LADO:
            raise ValueError(f"cada lado necesita {TIROS_POR_LADO} pateadores, no {len(lado)}")
        if any(not 0.0 < p < 1.0 for p in lado):
            raise ValueError(f"probabilidades de conversion fuera de (0, 1): {list(lado)}")
    da, db = _distribucion_goles(a), _distribucion_goles(b)
    gana = sum(qa * qb for i, qa in enumerate(da) for j, qb in enumerate(db) if i > j)
    empate = sum(qa * db[i] for i, qa in enumerate(da))
    return gana + 0.5 * empate
