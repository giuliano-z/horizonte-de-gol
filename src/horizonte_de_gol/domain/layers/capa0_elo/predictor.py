"""Capa 0 - prediccion W/D/L basada en Elo. RF-002. Implementa CapaPredictiva."""

from horizonte_de_gol.domain.entities import ContextoPrediccion, PrediccionWDL


class Capa0Predictor:
    """Implementa CapaPredictiva (ADR-002): P(W)/P(D)/P(L) a partir de Elo + draw propensity (d)."""

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        """TODO RF-002.

        Leer ratings y d persistidos (infrastructure/persistence/ratings_store.py),
        aplicar la ventaja de local segun TipoSede del partido en `contexto`,
        y devolver una PrediccionWDL valida (suma 1.0 +-0.001).
        """
        raise NotImplementedError
