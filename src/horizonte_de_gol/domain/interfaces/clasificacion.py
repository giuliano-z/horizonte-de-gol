"""
Protocolo para selección de clasificados (ADR-004).
El SimuladorGrupos depende de esta abstracción, no de la implementación concreta.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np

from horizonte_de_gol.domain.entities.posicion_grupo import (
    CriterioClasificacion,
    PosicionGrupo,
    ResultadoClasificacion,
)


@runtime_checkable
class ProtocoloSeleccionClasificados(Protocol):
    """
    Contrato para la selección de clasificados al finalizar la fase de
    grupos. El `SimuladorGrupos` depende de esta abstracción, no de la
    implementación concreta.
    """

    def seleccionar(
        self,
        tablas_por_grupo: dict[str, list[PosicionGrupo]],
        criterio: CriterioClasificacion,
        rng: np.random.Generator,
    ) -> ResultadoClasificacion:
        """
        Parámetros:
          tablas_por_grupo : dict grupo_id → lista de PosicionGrupo,
                             ordenada por posición (1ro primero).
          criterio         : configuración de clasificación del torneo.
          rng              : np.random.Generator seeded — usado solo si
                             "sorteo" es el criterio de desempate final
                             y hay empate perfecto en todos los anteriores.
                             Garantiza RNF-003 (reproducibilidad).

        Retorna ResultadoClasificacion con los clasificados y el mapa
        de posiciones para el bracket.
        """
        ...
