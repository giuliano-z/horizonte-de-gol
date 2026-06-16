"""Capa 1 - prediccion W/D/L + matriz de marcadores via Dixon-Coles.

RF-004. Implementa CapaPredictiva.
"""

from horizonte_de_gol.domain.entities import ContextoPrediccion, MatrizGoles, PrediccionWDL


class Capa1Predictor:
    """Implementa CapaPredictiva (ADR-002): P(W)/P(D)/P(L) a partir de la matriz Dixon-Coles."""

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        """TODO RF-004.

        Leer alpha/beta/rho/gamma persistidos, construir la MatrizGoles
        (9x9, suma 1.0 +-0.001) y agregarla a P(W)/P(D)/P(L). Si algun
        equipo esta marcado como baja_confianza (RF-003), reflejarlo en
        MatrizGoles.baja_confianza.
        """
        raise NotImplementedError

    def matriz_goles(self, contexto: ContextoPrediccion) -> MatrizGoles:
        """Expone la matriz completa (RF-004b), por ejemplo para la CLI."""
        raise NotImplementedError
