"""Capa 1 - estimacion de parametros Dixon-Coles. RF-003."""

import pandas as pd

from horizonte_de_gol.domain.entities import ConfiguracionCapa1


class EstimadorDixonColes:
    """Implementa Estimador (RF-003): alpha/beta por equipo + rho/gamma globales.

    Para equipos con menos de `min_partidos_para_estimacion` partidos, usa el
    rating Elo (Capa 0, persistido por ratings_store.py) como prior y marca
    la estimacion como de baja confianza (RF-003, fallback).
    """

    def __init__(self, config: ConfiguracionCapa1) -> None:
        self._config = config

    def estimar(self, historico: pd.DataFrame) -> None:
        """TODO RF-003.

        MLE con time-decay xi (e^(-xi*t)) via scipy.optimize (ADR-003 S1).
        Persistir via infrastructure/persistence/dixon_coles_store.py,
        incluyendo el flag de baja_confianza por equipo.
        """
        raise NotImplementedError
