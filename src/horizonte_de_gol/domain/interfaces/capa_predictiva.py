"""CapaPredictiva - Protocol comun a Capa0Predictor, Capa1Predictor e IntegradorCapa2.

ADR-002 S2. predictor_final implementa este Protocol sin que quien lo usa
sepa como se armo (Decorator pattern).
"""

from typing import Protocol

from horizonte_de_gol.domain.entities import ContextoPrediccion, PrediccionWDL


class CapaPredictiva(Protocol):
    """Algo que, dado el contexto de un partido, produce una PrediccionWDL."""

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        ...
