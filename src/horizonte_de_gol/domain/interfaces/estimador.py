"""Estimador - Protocol para el paso de fit (entrenamiento offline). RF-001/003.

Separa estimacion (fit, sobre el historico) de prediccion (predict, por
partido) - ADR-002 S4. Devuelve los parametros estimados; persistirlos es
trabajo de infraestructura (ADR-006).
"""

from typing import Protocol, TypeVar

import pandas as pd

T_co = TypeVar("T_co", covariant=True)


class Estimador(Protocol[T_co]):
    """Calcula los parametros de una capa a partir de un historico de partidos."""

    def estimar(self, historico: pd.DataFrame) -> T_co: ...
