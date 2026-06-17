"""Capa 0 - estimacion de ratings Elo. RF-001."""

from pathlib import Path

import pandas as pd

from horizonte_de_gol.domain.entities import ConfiguracionCapa0, Equipo
from horizonte_de_gol.infrastructure.persistence.ratings_store import guardar_ratings


class EstimadorElo:
    """Implementa Estimador (RF-001): calcula ratings Elo equipo->rating.

    Recibe la configuracion (rating_inicial, k, ventaja_local) y la ruta de
    salida donde persistir los ratings al finalizar estimar().
    """

    def __init__(self, config: ConfiguracionCapa0, salida: Path) -> None:
        self._config = config
        self._salida = salida
        self._ratings: dict[Equipo, float] = {}

    def estimar(self, historico: pd.DataFrame) -> None:
        """Procesa el historico en orden cronologico y persiste los ratings.

        El DataFrame debe tener las columnas de COLUMNAS_REQUERIDAS
        (fecha, equipo_local, equipo_visitante, goles_local, goles_visitante,
        tipo_sede) y venir ordenado cronologicamente.

        Al finalizar, persiste los ratings via guardar_ratings().
        """
        self._ratings.clear()

        for _, row in historico.iterrows():
            local = Equipo(nombre=row["equipo_local"])
            visitante = Equipo(nombre=row["equipo_visitante"])
            goles_l = int(row["goles_local"])
            goles_v = int(row["goles_visitante"])
            tipo_sede = row["tipo_sede"]  # "local" o "neutral"

            R_A = self._ratings.get(local, self._config.rating_inicial)
            R_B = self._ratings.get(visitante, self._config.rating_inicial)

            # Ajuste de sede: solo para el calculo de E, no se persiste
            ajuste = 0 if tipo_sede == "neutral" else self._config.ventaja_local
            R_A_ajust = R_A + ajuste
            R_B_ajust = R_B

            E_A = 1.0 / (1.0 + 10.0 ** ((R_B_ajust - R_A_ajust) / 400.0))
            E_B = 1.0 - E_A

            if goles_l > goles_v:
                S_A, S_B = 1.0, 0.0
            elif goles_l < goles_v:
                S_A, S_B = 0.0, 1.0
            else:
                S_A, S_B = 0.5, 0.5

            self._ratings[local] = R_A + self._config.k * (S_A - E_A)
            self._ratings[visitante] = R_B + self._config.k * (S_B - E_B)

        # TODO RF-002: calibrar parametro d sobre el dataset de entrenamiento.
        d_calibrado = 0.0  # placeholder, se calibra en RF-002
        guardar_ratings(self._salida, self._ratings, d_calibrado)
