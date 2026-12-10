"""Entidades del dominio. RF-001 a RF-012."""

from horizonte_de_gol.domain.entities.configuracion import (
    ConfiguracionCapa0,
    ConfiguracionCapa1,
    ConfiguracionCapa2,
    ConfiguracionPipeline,
)
from horizonte_de_gol.domain.entities.contexto import ContextoPrediccion
from horizonte_de_gol.domain.entities.delta_logit import ContribucionFactor, DeltaLogit
from horizonte_de_gol.domain.entities.equipo import Equipo
from horizonte_de_gol.domain.entities.parametros import (
    ArtefactosModelo,
    DiagnosticoCapa2,
    DiagnosticoDixonColes,
    ParametrosCapa0,
    ParametrosCapa1,
    ParametrosCapa2,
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
from horizonte_de_gol.domain.entities.resultado_simulacion import (
    COLUMNAS_RESUMEN,
    FinalProbable,
    ProbabilidadesEquipo,
    ResultadoTorneo,
)
from horizonte_de_gol.domain.entities.torneo import (
    RONDAS,
    CruceEliminatorio,
    DefinicionTorneo,
)

__all__ = [
    "COLUMNAS_RESUMEN",
    "RONDAS",
    "ArtefactosModelo",
    "ConfiguracionCapa0",
    "ConfiguracionCapa1",
    "ConfiguracionCapa2",
    "ConfiguracionPipeline",
    "ContextoPrediccion",
    "ContribucionFactor",
    "CriterioClasificacion",
    "CruceEliminatorio",
    "DefinicionTorneo",
    "DeltaLogit",
    "DiagnosticoCapa2",
    "DiagnosticoDixonColes",
    "Equipo",
    "FinalProbable",
    "MatrizGoles",
    "ParametrosCapa0",
    "ParametrosCapa1",
    "ParametrosCapa2",
    "ParametrosEquipoDC",
    "Partido",
    "PosicionGrupo",
    "PrediccionWDL",
    "ProbabilidadesEquipo",
    "ResultadoCalibracionD",
    "ResultadoClasificacion",
    "ResultadoTorneo",
    "TipoSede",
]
