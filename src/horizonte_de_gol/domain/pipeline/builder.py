"""PipelineBuilder - composition root del dominio. ADR-002 S2/S3, ADR-006.

Unico lugar que sabe como se arma predictor_final a partir de una
ConfiguracionPipeline y de los artefactos ya cargados: elige Capa0Predictor o
Capa1Predictor como P_base segun nivel_maximo_capa, y lo decora con
IntegradorCapa2 si nivel_maximo_capa >= 2, usando los factores activos del
registry.

RF-014 (backtesting) reutiliza esta misma clase variando
ConfiguracionPipeline.nivel_maximo_capa.
"""

from horizonte_de_gol.domain.entities import ArtefactosModelo, ConfiguracionPipeline
from horizonte_de_gol.domain.interfaces import CapaPredictiva
from horizonte_de_gol.domain.layers.capa0_elo.predictor import Capa0Predictor
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import Capa1Predictor
from horizonte_de_gol.domain.layers.capa2_factores import registry as capa2_registry
from horizonte_de_gol.domain.layers.capa2_factores.integrador import IntegradorCapa2


class PipelineBuilder:
    """Construye predictor_final: CapaPredictiva, a partir de config + artefactos."""

    def __init__(self, config: ConfiguracionPipeline, artefactos: ArtefactosModelo) -> None:
        self._config = config
        self._artefactos = artefactos

    def construir(self) -> CapaPredictiva:
        if self._config.nivel_maximo_capa >= 1:
            if self._artefactos.capa1 is None:
                raise ValueError(
                    f"nivel_maximo_capa={self._config.nivel_maximo_capa} necesita los "
                    "parametros Dixon-Coles (Capa 1) y no estan cargados. "
                    "Correr 'horizonte-de-gol dixon-coles estimar'."
                )
            p_base: CapaPredictiva = Capa1Predictor(self._artefactos.capa1)
        else:
            p_base = Capa0Predictor(self._artefactos.capa0)

        if self._config.nivel_maximo_capa < 2:
            return p_base

        disponibles = capa2_registry.factores_disponibles()
        desconocidos = self._config.capa2.factores_activos - disponibles.keys()
        if desconocidos:
            raise ValueError(
                f"Factores de Capa 2 no registrados: {sorted(desconocidos)}. "
                f"Disponibles: {sorted(disponibles)}"
            )
        factores = [
            disponibles[nombre](self._config.capa2, self._coeficiente(nombre))
            for nombre in sorted(self._config.capa2.factores_activos)
        ]
        return IntegradorCapa2(p_base, factores)

    def _coeficiente(self, nombre: str) -> float:
        """Override de la config si existe; si no, el calibrado. Nunca un default (ADR-008)."""
        override = self._config.capa2.coeficientes.get(nombre)
        if override is not None:
            return override
        capa2 = self._artefactos.capa2
        if capa2 is None or nombre not in capa2.coeficientes:
            raise ValueError(
                f"El factor '{nombre}' no tiene coeficiente: correr "
                "'horizonte-de-gol capa2 calibrar' o fijarlo en capa2_factores.coeficientes."
            )
        return capa2.coeficientes[nombre]
