"""
Implementación de ProtocoloSeleccionClasificados (ADR-004).
Stub — lanzará NotImplementedError hasta implementar el algoritmo.
"""

from __future__ import annotations

import numpy as np

from horizonte_de_gol.domain.entities.posicion_grupo import (
    CriterioClasificacion,
    PosicionGrupo,
    ResultadoClasificacion,
)
from horizonte_de_gol.domain.interfaces.clasificacion import (
    ProtocoloSeleccionClasificados,
)


class ClassificationEngine:
    """
    Implementación de ProtocoloSeleccionClasificados.

    Algoritmo de selección de mejores terceros:
      1. Recolectar todos los equipos con posicion==3 de cada grupo.
      2. Ordenarlos aplicando los criterios de CriterioClasificacion en orden.
      3. Seleccionar los primeros N (criterio.mejores_terceros).
      4. Si en algún punto del ordenamiento hay empate y el criterio
         siguiente es "sorteo", usar rng para resolver.
    """

    def seleccionar(
        self,
        tablas_por_grupo: dict[str, list[PosicionGrupo]],
        criterio: CriterioClasificacion,
        rng: np.random.Generator,
    ) -> ResultadoClasificacion:
        raise NotImplementedError(
            "TODO ADR-004: implementar ClassificationEngine.seleccionar(). "
            "Ver criterio en CriterioClasificacion y algoritmo en ADR-004."
        )

    def _ordenar_terceros(
        self,
        terceros: list[PosicionGrupo],
        criterios: tuple[str, ...],
        rng: np.random.Generator,
    ) -> list[PosicionGrupo]:
        """
        Ordena la lista de terceros aplicando los criterios en orden.
        "sorteo" como criterio final asigna un float aleatorio (rng) a
        cada elemento para romper empates de forma determinista.
        """
        raise NotImplementedError(
            "TODO ADR-004: implementar _ordenar_terceros(). "
            "Considerar usar numpy argsort sobre array de claves."
        )
