"""Estimador - Protocol para el paso de fit (entrenamiento offline). RF-001/003.

Separa estimacion (fit, sobre el historico completo) de prediccion (predict,
por partido) - ADR-002 S4.
"""

from typing import Protocol

import pandas as pd


class Estimador(Protocol):
    """Calcula y persiste artefactos a partir de un historico de partidos."""

    def estimar(self, historico: pd.DataFrame) -> None:
        """Calcula los artefactos de esta capa y los persiste (infrastructure/persistence)."""
        ...
