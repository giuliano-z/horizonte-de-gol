"""Metricas de backtesting: accuracy, Brier Score, Log-Loss. RF-014."""

from horizonte_de_gol.domain.entities import PrediccionWDL


def accuracy(predicciones: list[PrediccionWDL], resultados: list[str]) -> float:
    """TODO RF-014.

    Proporcion de partidos donde la clase con mayor probabilidad
    (W/D/L) coincide con el resultado real.
    """
    raise NotImplementedError


def brier_score(predicciones: list[PrediccionWDL], resultados: list[str]) -> float:
    """TODO RF-014. Brier Score multiclase (W/D/L)."""
    raise NotImplementedError


def log_loss(predicciones: list[PrediccionWDL], resultados: list[str]) -> float:
    """TODO RF-014. Log-Loss multiclase (W/D/L); clampear probabilidades para evitar log(0)."""
    raise NotImplementedError
