"""Carga de la definicion de un torneo desde YAML (RF-010/011, RNF-009, ADR-009).

El esquema Pydantic valida tipos y campos; las reglas de coherencia (grupos,
llave, cupos de terceros) las valida DefinicionTorneo en el dominio.
"""

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from horizonte_de_gol.domain.entities import (
    CriterioClasificacion,
    CruceEliminatorio,
    DefinicionTorneo,
    Equipo,
    Partido,
    TipoSede,
)


class TorneoInvalidoError(ValueError):
    """El archivo del torneo no existe, no es YAML valido o no respeta el esquema."""


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _ClasificacionSchema(_Estricto):
    primeros: int = Field(ge=0)
    segundos: int = Field(ge=0)
    mejores_terceros: int = Field(ge=0)
    criterios_grupo: list[str] = Field(min_length=1)
    criterios_terceros: list[str] = Field(min_length=1)


class _PartidoSchema(_Estricto):
    fecha: date
    local: str = Field(min_length=1)
    visitante: str = Field(min_length=1)
    sede: Literal["local", "neutral", "visitante"]


class _CruceSchema(_Estricto):
    id: int
    ronda: str
    a: str
    b: str
    pais_sede: str | None = None


class _TorneoSchema(_Estricto):
    nombre: str = Field(min_length=1)
    competicion: str = Field(min_length=1)
    fecha_inicio: date
    clasificacion: _ClasificacionSchema
    grupos: dict[str, list[str]] = Field(min_length=1)
    partidos_grupo: list[_PartidoSchema]
    llave: list[_CruceSchema] = Field(min_length=1)


def cargar_torneo(path: Path) -> DefinicionTorneo:
    """Lee y valida un torneo.

    Raises:
        TorneoInvalidoError: archivo ausente, YAML roto, esquema o coherencia invalidos.
    """
    if not path.exists():
        raise TorneoInvalidoError(f"No existe el archivo del torneo '{path}'.")
    try:
        crudo = yaml.safe_load(path.read_text(encoding="utf-8"))
        schema = _TorneoSchema.model_validate(crudo)
    except (yaml.YAMLError, ValidationError) as e:
        raise TorneoInvalidoError(f"Torneo invalido en '{path}': {e}") from e

    try:
        clasificacion = schema.clasificacion
        return DefinicionTorneo(
            nombre=schema.nombre,
            competicion=schema.competicion,
            fecha_inicio=schema.fecha_inicio,
            grupos={
                letra: tuple(Equipo(n) for n in nombres) for letra, nombres in schema.grupos.items()
            },
            partidos_grupo=tuple(
                Partido(Equipo(p.local), Equipo(p.visitante), p.fecha, TipoSede(p.sede))
                for p in schema.partidos_grupo
            ),
            criterio=CriterioClasificacion(
                primeros=clasificacion.primeros,
                segundos=clasificacion.segundos,
                mejores_terceros=clasificacion.mejores_terceros,
                criterios_desempate=tuple(clasificacion.criterios_terceros),
            ),
            criterios_grupo=tuple(clasificacion.criterios_grupo),
            llave=tuple(
                CruceEliminatorio(c.id, c.ronda, c.a, c.b, c.pais_sede) for c in schema.llave
            ),
        )
    except (ValueError, KeyError) as e:
        raise TorneoInvalidoError(f"Torneo invalido en '{path}': {e}") from e
