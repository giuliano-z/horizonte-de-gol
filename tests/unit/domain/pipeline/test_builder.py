"""PipelineBuilder arma el predictor correcto para las 4 configuraciones de RF-014."""

import pytest

from horizonte_de_gol.domain.entities import ConfiguracionPipeline
from horizonte_de_gol.domain.layers.capa0_elo.predictor import Capa0Predictor
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import Capa1Predictor
from horizonte_de_gol.domain.layers.capa2_factores.integrador import IntegradorCapa2
from horizonte_de_gol.domain.pipeline.builder import PipelineBuilder


@pytest.mark.parametrize(
    ("nivel", "tipo_esperado"),
    [
        (0, Capa0Predictor),
        (1, Capa1Predictor),
        (2, IntegradorCapa2),
        (3, IntegradorCapa2),
    ],
)
def test_pipeline_builder_arma_el_predictor_correcto(nivel: int, tipo_esperado: type) -> None:
    config = ConfiguracionPipeline(nivel_maximo_capa=nivel)
    predictor = PipelineBuilder(config).construir()
    assert isinstance(predictor, tipo_esperado)


def test_integrador_capa2_recibe_solo_factores_activos() -> None:
    config = ConfiguracionPipeline(nivel_maximo_capa=2)
    config = ConfiguracionPipeline(
        nivel_maximo_capa=2,
        capa2=type(config.capa2)(factores_activos=frozenset({"forma"})),
    )
    predictor = PipelineBuilder(config).construir()
    assert isinstance(predictor, IntegradorCapa2)
    assert [f.nombre for f in predictor._factores] == ["forma"]
