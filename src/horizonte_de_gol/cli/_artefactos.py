"""Armado de ArtefactosModelo para la CLI (composition root, ADR-006).

Carga solo lo que el nivel pedido necesita: pedir nivel 1 sin haber estimado
Dixon-Coles falla con el comando a correr, no con un predictor vacio.
"""

from pathlib import Path

from horizonte_de_gol.domain.entities import ArtefactosModelo, ConfiguracionPipeline
from horizonte_de_gol.infrastructure.persistence.capa2_store import cargar_parametros_capa2
from horizonte_de_gol.infrastructure.persistence.dixon_coles_store import cargar_parametros_capa1
from horizonte_de_gol.infrastructure.persistence.ratings_store import cargar_parametros_capa0


def cargar_artefactos(
    config: ConfiguracionPipeline, ratings: Path, dixon_coles: Path, capa2: Path
) -> ArtefactosModelo:
    """Raises ArtefactoNoDisponibleError si falta un artefacto que el nivel necesita.

    Los coeficientes de Capa 2 solo se exigen si algun factor activo no tiene
    override en la config.
    """
    nivel = config.nivel_maximo_capa
    necesita_capa2 = nivel >= 2 and bool(
        config.capa2.factores_activos - config.capa2.coeficientes.keys()
    )
    return ArtefactosModelo(
        capa0=cargar_parametros_capa0(ratings, config.capa0),
        capa1=cargar_parametros_capa1(dixon_coles) if nivel >= 1 else None,
        capa2=cargar_parametros_capa2(capa2) if necesita_capa2 else None,
    )
