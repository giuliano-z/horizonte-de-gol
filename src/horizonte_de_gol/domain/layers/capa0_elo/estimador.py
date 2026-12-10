"""Capa 0 - estimacion de ratings Elo. RF-001.

Dominio puro (ADR-006): recibe el historico ya cargado y validado por
infraestructura y devuelve los ratings. No persiste nada.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass

import pandas as pd

from horizonte_de_gol.domain.entities import ConfiguracionCapa0, Equipo, TipoSede
from horizonte_de_gol.domain.layers.capa0_elo._formulas import actualizar_elo
from horizonte_de_gol.domain.layers.capa0_elo.predictor import ventaja_por_sede


def _goles_a_score(goles_a: int, goles_b: int) -> float:
    """Mapea (goles_a, goles_b) a score_a (1.0 = gana A, 0.5 = empate, 0.0 = gana B)."""
    if goles_a > goles_b:
        return 1.0
    if goles_a < goles_b:
        return 0.0
    return 0.5


@dataclass(frozen=True)
class PasoElo:
    """Un partido del recorrido rolling, con los ratings VIGENTES ANTES de jugarse."""

    local: Equipo
    visitante: Equipo
    rating_local: float
    rating_visitante: float
    ventaja: float
    score_local: float


def recorrer_historico(
    historico: pd.DataFrame,
    config: ConfiguracionCapa0,
    ratings: dict[Equipo, float],
) -> Iterator[PasoElo]:
    """Recorre el historico en orden y actualiza `ratings` en el lugar.

    Antes de aplicar cada partido emite un PasoElo con los ratings previos:
    es lo que necesita la calibracion rolling de d (RF-002) y lo que usa
    EstimadorElo para llegar a los ratings finales (RF-001). Una unica
    implementacion de la regla de actualizacion para los dos usos.

    El DataFrame debe tener las columnas de cargar_historico (fecha,
    equipo_local, equipo_visitante, goles_local, goles_visitante, tipo_sede),
    solo partidos jugados y en orden cronologico.
    """
    if not historico["fecha"].is_monotonic_increasing:
        raise ValueError("El historico debe venir en orden cronologico (Elo depende del orden).")
    columnas = ("equipo_local", "equipo_visitante", "goles_local", "goles_visitante", "tipo_sede")
    for local_nombre, visitante_nombre, goles_l, goles_v, tipo_sede in historico[
        list(columnas)
    ].itertuples(index=False, name=None):
        local = Equipo(nombre=str(local_nombre))
        visitante = Equipo(nombre=str(visitante_nombre))
        r_a = ratings.get(local, config.rating_inicial)
        r_b = ratings.get(visitante, config.rating_inicial)
        # Ajuste de sede: solo para el calculo de E, no se persiste
        try:
            sede = TipoSede(tipo_sede)
        except ValueError:
            raise ValueError(
                f"tipo_sede invalido {tipo_sede!r} en {local.nombre} vs {visitante.nombre}; "
                f"esperado uno de {[s.value for s in TipoSede]}"
            ) from None
        ventaja = ventaja_por_sede(sede, config.ventaja_local)
        score_a = _goles_a_score(int(goles_l), int(goles_v))

        yield PasoElo(local, visitante, r_a, r_b, ventaja, score_a)

        nuevo_a, nuevo_b = actualizar_elo(r_a, r_b, score_a, config.k, ventaja_local=ventaja)
        ratings[local] = nuevo_a
        ratings[visitante] = nuevo_b


class EstimadorElo:
    """Implementa Estimador (RF-001): calcula la tabla equipo -> rating Elo."""

    def __init__(self, config: ConfiguracionCapa0) -> None:
        self._config = config

    def estimar(
        self,
        historico: pd.DataFrame,
        ratings_iniciales: Mapping[Equipo, float] | None = None,
    ) -> dict[Equipo, float]:
        """Procesa el historico en orden cronologico y devuelve los ratings finales.

        Args:
            historico: partidos jugados, en el formato de cargar_historico.
            ratings_iniciales: estado previo desde el cual seguir (por ejemplo,
                ratings ya calculados hasta una fecha). Sin estado previo,
                todo equipo arranca en `rating_inicial`.
        """
        ratings: dict[Equipo, float] = dict(ratings_iniciales or {})
        for _ in recorrer_historico(historico, self._config, ratings):
            pass
        return ratings
