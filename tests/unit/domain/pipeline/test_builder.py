"""PipelineBuilder arma el predictor correcto para las 4 configuraciones de RF-014."""

from datetime import date

import pytest

from horizonte_de_gol.domain.entities import (
    ArtefactosModelo,
    ConfiguracionCapa2,
    ConfiguracionPipeline,
    Equipo,
    ParametrosCapa0,
    ParametrosCapa1,
    ParametrosCapa2,
    ParametrosEquipoDC,
)
from horizonte_de_gol.domain.layers.capa0_elo.predictor import Capa0Predictor
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import Capa1Predictor
from horizonte_de_gol.domain.layers.capa2_factores.integrador import IntegradorCapa2
from horizonte_de_gol.domain.pipeline.builder import PipelineBuilder

_CAPA0 = ParametrosCapa0(
    ratings={Equipo("A"): 1600.0}, d=0.3, ventaja_local=100.0, rating_inicial=1500.0
)
_CAPA1 = ParametrosCapa1(
    equipos={
        Equipo("A"): ParametrosEquipoDC(alpha=0.3, beta=0.2, baja_confianza=False, n_partidos=9)
    },
    intercepto=0.1,
    gamma=0.25,
    rho=-0.07,
    por_defecto=ParametrosEquipoDC(alpha=0.0, beta=0.0, baja_confianza=True, n_partidos=0),
    fecha_referencia=date(2026, 6, 11),
)
_CAPA2 = ParametrosCapa2(
    coeficientes={"forma": 0.1, "h2h": 0.3, "descanso": 0.0}, fecha_corte=date(2026, 6, 11)
)
_ARTEFACTOS = ArtefactosModelo(capa0=_CAPA0, capa1=_CAPA1, capa2=_CAPA2)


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
    assert [f.nombre for f in predictor.factores] == ["forma"]


def test_factor_no_registrado_falla_explicito() -> None:
    """Un factor desconocido no se ignora en silencio (constitucion §2)."""
    config = ConfiguracionPipeline(
        nivel_maximo_capa=2,
        capa2=ConfiguracionCapa2(factores_activos=frozenset({"clima"})),
    )
    with pytest.raises(ValueError, match="no registrados"):
        PipelineBuilder(config, _ARTEFACTOS).construir()


def test_capa1_recibe_los_parametros_de_los_artefactos() -> None:
    predictor = PipelineBuilder(ConfiguracionPipeline(nivel_maximo_capa=1), _ARTEFACTOS).construir()
    assert isinstance(predictor, Capa1Predictor)
    assert predictor.parametros is _CAPA1


@pytest.mark.parametrize("nivel", [1, 2, 3])
def test_nivel_que_necesita_capa1_sin_artefacto_falla_explicito(nivel: int) -> None:
    """ADR-006: sin parametros Dixon-Coles no se arma un predictor que no puede predecir."""
    artefactos = ArtefactosModelo(capa0=_CAPA0, capa1=None, capa2=None)
    with pytest.raises(ValueError, match="dixon-coles estimar"):
        PipelineBuilder(ConfiguracionPipeline(nivel_maximo_capa=nivel), artefactos).construir()


def test_nivel0_no_necesita_capa1() -> None:
    artefactos = ArtefactosModelo(capa0=_CAPA0, capa1=None, capa2=None)
    predictor = PipelineBuilder(ConfiguracionPipeline(nivel_maximo_capa=0), artefactos).construir()
    assert isinstance(predictor, Capa0Predictor)


def test_factor_activo_sin_coeficiente_falla_explicito() -> None:
    """ADR-008: un factor sin coeficiente calibrado ni override no se arma con un default."""
    config = ConfiguracionPipeline(
        nivel_maximo_capa=2, capa2=ConfiguracionCapa2(factores_activos=frozenset({"forma"}))
    )
    artefactos = ArtefactosModelo(capa0=_CAPA0, capa1=_CAPA1, capa2=None)
    with pytest.raises(ValueError, match="capa2 calibrar"):
        PipelineBuilder(config, artefactos).construir()


def test_override_de_la_config_gana_sobre_el_calibrado() -> None:
    from horizonte_de_gol.domain.layers.capa2_factores.forma import FactorForma

    config = ConfiguracionPipeline(
        nivel_maximo_capa=2,
        capa2=ConfiguracionCapa2(
            factores_activos=frozenset({"forma"}), coeficientes={"forma": 0.9}
        ),
    )
    artefactos = ArtefactosModelo(capa0=_CAPA0, capa1=_CAPA1, capa2=None)
    predictor = PipelineBuilder(config, artefactos).construir()
    assert isinstance(predictor, IntegradorCapa2)
    factor = predictor.factores[0]
    assert isinstance(factor, FactorForma)
    assert factor._coeficiente == 0.9
