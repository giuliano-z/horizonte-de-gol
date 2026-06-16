"""PipelineBuilder - composition root. ADR-002 S2/S3.

Unico lugar que sabe como se arma predictor_final a partir de una
ConfiguracionPipeline: elige Capa0Predictor o Capa1Predictor como P_base
segun nivel_maximo_capa, y lo decora con IntegradorCapa2 si
nivel_maximo_capa >= 2, usando los factores activos del registry.

RF-014 (backtesting) reutiliza esta misma clase variando
ConfiguracionPipeline.nivel_maximo_capa.
"""

from horizonte_de_gol.domain.entities import ConfiguracionPipeline
from horizonte_de_gol.domain.interfaces import CapaPredictiva
from horizonte_de_gol.domain.layers.capa0_elo.predictor import Capa0Predictor
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import Capa1Predictor
from horizonte_de_gol.domain.layers.capa2_factores import registry as capa2_registry
from horizonte_de_gol.domain.layers.capa2_factores.integrador import IntegradorCapa2


class PipelineBuilder:
    """Construye predictor_final: CapaPredictiva, a partir de una ConfiguracionPipeline."""

    def __init__(self, config: ConfiguracionPipeline) -> None:
        self._config = config

    def construir(self) -> CapaPredictiva:
        if self._config.nivel_maximo_capa >= 1:
            p_base: CapaPredictiva = Capa1Predictor()
        else:
            p_base = Capa0Predictor()

        if self._config.nivel_maximo_capa < 2:
            return p_base

        disponibles = capa2_registry.factores_disponibles()
        factores = [
            disponibles[nombre]()
            for nombre in self._config.capa2.factores_activos
            if nombre in disponibles
        ]
        return IntegradorCapa2(p_base, factores)
