"""Capa 0 - estimacion de ratings Elo. RF-001."""

import pandas as pd

from horizonte_de_gol.domain.entities import ConfiguracionCapa0


class EstimadorElo:
    """Implementa Estimador (RF-001): calcula ratings Elo equipo->rating."""

    def __init__(self, config: ConfiguracionCapa0) -> None:
        self._config = config

    def estimar(self, historico: pd.DataFrame) -> None:
        """TODO RF-001.

        Procesar el historico en orden cronologico, actualizar Elo con K=32
        y la ventaja de local segun TipoSede (RF-001), persistir via
        infrastructure/persistence/ratings_store.py. Tambien calibra el
        parametro d de draw propensity (RF-002) y lo persiste junto con los
        ratings.
        """
        raise NotImplementedError
