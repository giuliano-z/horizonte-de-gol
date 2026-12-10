"""PipelineBuilder arma el predictor correcto para las 4 configuraciones de RF-014."""

import pytest

from horizonte_de_gol.domain.entities import (
    ArtefactosModelo,
    ConfiguracionCapa2,
    ConfiguracionPipeline,
    Equipo,
    ParametrosCapa0,
)
from horizonte_de_gol.domain.layers.capa0_elo.predictor import Capa0Predictor
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import Capa1Predictor
from horizonte_de_gol.domain.layers.capa2_factores.integrador import IntegradorCapa2
from horizonte_de_gol.domain.pipeline.builder import PipelineBuilder

_ARTEFACTOS = ArtefactosModelo(
    capa0=ParametrosCapa0(
        ratings={Equipo("A"): 1600.0}, d=0.3, ventaja_local=100.0, rating_inicial=1500.0
    )
)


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
    predictor = PipelineBuilder(config, _ARTEFACTOS).construir()
    assert isinstance(predictor, tipo_esperado)


def test_capa0_recibe_los_parametros_de_los_artefactos() -> None:
    predictor = PipelineBuilder(ConfiguracionPipeline(nivel_maximo_capa=0), _ARTEFACTOS).construir()
    assert isinstance(predictor, Capa0Predictor)
    assert predictor.parametros is _ARTEFACTOS.capa0


def test_integrador_capa2_recibe_solo_factores_activos() -> None:
    config = ConfiguracionPipeline(
        nivel_maximo_capa=2,
        capa2=ConfiguracionCapa2(factores_activos=frozenset({"forma"})),
    )
    predictor = PipelineBuilder(config, _ARTEFACTOS).construir()
    assert isinstance(predictor, IntegradorCapa2)
    assert [f.nombre for f in predictor._factores] == ["forma"]


def test_factor_no_registrado_falla_explicito() -> None:
    """Un factor desconocido no se ignora en silencio (constitucion §2)."""
    config = ConfiguracionPipeline(
        nivel_maximo_capa=2,
        capa2=ConfiguracionCapa2(factores_activos=frozenset({"clima"})),
    )
    with pytest.raises(ValueError, match="no registrados"):
        PipelineBuilder(config, _ARTEFACTOS).construir()
