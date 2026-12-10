"""Entidades del dominio. RF-001 a RF-012."""

from horizonte_de_gol.domain.entities.configuracion import (
    ConfiguracionCapa0,
    ConfiguracionCapa1,
    ConfiguracionCapa2,
    ConfiguracionPipeline,
)
from horizonte_de_gol.domain.entities.contexto import ContextoPrediccion
from horizonte_de_gol.domain.entities.delta_logit import DeltaLogit
from horizonte_de_gol.domain.entities.equipo import Equipo
from horizonte_de_gol.domain.entities.parametros import (
    ArtefactosModelo,
    DiagnosticoDixonColes,
    ParametrosCapa0,
    ParametrosCapa1,
    ParametrosEquipoDC,
    ResultadoCalibracionD,
)
from horizonte_de_gol.domain.entities.partido import Partido, TipoSede
from horizonte_de_gol.domain.entities.posicion_grupo import (
    CriterioClasificacion,
    PosicionGrupo,
    ResultadoClasificacion,
)
from horizonte_de_gol.domain.entities.prediccion import MatrizGoles, PrediccionWDL
from horizonte_de_gol.domain.entities.resultado_simulacion import ProbabilidadesEquipo

__all__ = [
    "ArtefactosModelo",
    "ConfiguracionCapa0",
    "ConfiguracionCapa1",
    "ConfiguracionCapa2",
    "ConfiguracionPipeline",
    "ContextoPrediccion",
    "CriterioClasificacion",
    "DeltaLogit",
    "DiagnosticoDixonColes",
    "Equipo",
    "MatrizGoles",
    "ParametrosCapa0",
    "ParametrosCapa1",
    "ParametrosEquipoDC",
    "Partido",
    "PosicionGrupo",
    "PrediccionWDL",
    "ProbabilidadesEquipo",
    "ResultadoCalibracionD",
    "ResultadoClasificacion",
    "TipoSede",
]
