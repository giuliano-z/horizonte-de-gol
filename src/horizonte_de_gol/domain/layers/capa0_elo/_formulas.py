"""Formulas Elo compartidas entre EstimadorElo, CalibradorElo y Capa0Predictor.

Modulo privado (prefijo _) — no forma parte de la API publica del paquete.
Agnostico al dominio: no importa TipoSede, Equipo ni ninguna entidad.
Recibe parametros escalares y devuelve escalares.

RF-001/002.
"""

import math


def expected_score(
    rating_a: float,
    rating_b: float,
    ventaja_local: float = 0.0,
) -> tuple[float, float]:
    """Expected score Elo para A (local) y B (visitante).

    ventaja_local se suma al rating de A (tipicamente +100 para sede local,
    0 para sede neutral).

    Invariante: E_A + E_B == 1.0 (exacto por construccion).
    """
    diff = rating_b - (rating_a + ventaja_local)
    E_A = 1.0 / (1.0 + 10.0 ** (diff / 400.0))
    E_B = 1.0 - E_A
    return E_A, E_B


def actualizar_elo(
    r_a: float,
    r_b: float,
    score_a: float,
    k: float,
    ventaja_local: float = 0.0,
) -> tuple[float, float]:
    """Nuevos ratings post-partido segun Elo clasico (sin margin of victory).

    Args:
        r_a: rating actual del equipo A (local).
        r_b: rating actual del equipo B (visitante).
        score_a: resultado desde la perspectiva de A.
            1.0 = gana A, 0.5 = empate, 0.0 = gana B.
        k: factor K de Elo (tipicamente 32).
        ventaja_local: ajuste de sede para el calculo de expected score
            (tipicamente +100 para local, 0 para neutral).

    Returns:
        (nuevo_r_a, nuevo_r_b)
    """
    E_A, E_B = expected_score(r_a, r_b, ventaja_local)
    score_b = 1.0 - score_a
    nuevo_a = r_a + k * (score_a - E_A)
    nuevo_b = r_b + k * (score_b - E_B)
    return nuevo_a, nuevo_b
