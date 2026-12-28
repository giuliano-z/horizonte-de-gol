"""Partidos destacados de la web, cargados de un YAML (RF-020, ADR-013).

Un destacado es un partido futuro que la web muestra con su propia pagina: la
final de un torneo, un clasico. Se cargan a mano porque son pocos y se eligen.
"""

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

SLUG = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class DestacadosInvalidosError(ValueError):
    """El archivo de destacados no existe, no es YAML valido o no respeta el esquema."""


@dataclass(frozen=True)
class Pateador:
    nombre: str
    convertidos: int
    pateados: int


@dataclass(frozen=True)
class PenalesDestacado:
    """Los cinco pateadores de cada lado para la tanda (RF-022) y de donde salen sus registros."""

    local: tuple[Pateador, ...]
    visitante: tuple[Pateador, ...]
    fuente: str
    nota: str | None = None


@dataclass(frozen=True)
class ResultadoDestacado:
    """Como termino: goles a los 90 minutos y, si era de eliminacion, quien lo gano al final."""

    goles_local: int
    goles_visitante: int
    fuente: str
    gana: Literal["local", "visitante"] | None = None
    detalle: str | None = None


@dataclass(frozen=True)
class PartidoDestacado:
    slug: str
    titulo: str
    competicion: str
    fecha: date
    hora: str | None
    local: str
    visitante: str
    sede: Literal["neutral", "local"]
    lugar: str | None
    eliminacion: bool
    modelo: Literal["clubes"]
    fuente: str
    """De donde sale el dato del partido (fecha, sede, formato): un enlace oficial o de prensa."""
    penales: PenalesDestacado | None = None
    resultado: ResultadoDestacado | None = None


class _PateadorSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    nombre: str = Field(min_length=1, max_length=40)
    convertidos: int = Field(ge=0)
    pateados: int = Field(ge=0)

    @model_validator(mode="after")
    def _coherente(self) -> "_PateadorSchema":
        if self.convertidos > self.pateados:
            raise ValueError(f"{self.nombre}: mas convertidos que pateados")
        return self


class _PenalesSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    local: list[_PateadorSchema] = Field(min_length=5, max_length=5)
    visitante: list[_PateadorSchema] = Field(min_length=5, max_length=5)
    fuente: str = Field(pattern=r"^https://")
    nota: str | None = Field(default=None, max_length=300)


class _ResultadoSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    goles_local: int = Field(ge=0)
    goles_visitante: int = Field(ge=0)
    fuente: str = Field(pattern=r"^https://")
    gana: Literal["local", "visitante"] | None = None
    detalle: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _coherente(self) -> "_ResultadoSchema":
        diferencia = self.goles_local - self.goles_visitante
        if diferencia and self.gana not in (None, "local" if diferencia > 0 else "visitante"):
            raise ValueError("gana no coincide con los goles de los 90 minutos")
        return self


class _DestacadoSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    slug: str = Field(pattern=SLUG, max_length=60)
    titulo: str = Field(min_length=1, max_length=80)
    competicion: str = Field(min_length=1, max_length=80)
    fecha: date
    hora: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    local: str = Field(min_length=1)
    visitante: str = Field(min_length=1)
    sede: Literal["neutral", "local"]
    lugar: str | None = Field(default=None, max_length=80)
    eliminacion: bool
    modelo: Literal["clubes"]
    fuente: str = Field(pattern=r"^https://")
    penales: _PenalesSchema | None = None
    resultado: _ResultadoSchema | None = None

    @model_validator(mode="after")
    def _distintos(self) -> "_DestacadoSchema":
        if self.local == self.visitante:
            raise ValueError("local y visitante tienen que ser distintos")
        if self.resultado is not None and self.eliminacion != (self.resultado.gana is not None):
            raise ValueError("el resultado dice quien gana si, y solo si, es de eliminacion")
        return self


class _ArchivoSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    destacados: list[_DestacadoSchema]


def cargar_destacados(path: Path) -> tuple[PartidoDestacado, ...]:
    """Lee los destacados en el orden del archivo.

    Raises:
        DestacadosInvalidosError: si el archivo falta, no es YAML, no respeta el
            esquema o repite un slug.
    """
    try:
        crudo = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise DestacadosInvalidosError(f"no existe el archivo de destacados '{path}'") from None
    except yaml.YAMLError as e:
        raise DestacadosInvalidosError(f"'{path}' no es YAML valido: {e}") from None
    try:
        archivo = _ArchivoSchema.model_validate(crudo)
    except ValidationError as e:
        raise DestacadosInvalidosError(f"'{path}' no respeta el esquema: {e}") from None
    slugs = [d.slug for d in archivo.destacados]
    if len(slugs) != len(set(slugs)):
        raise DestacadosInvalidosError(f"'{path}' repite un slug: {slugs}")
    return tuple(_a_entidad(d) for d in archivo.destacados)


def _a_entidad(d: _DestacadoSchema) -> PartidoDestacado:
    datos = d.model_dump(exclude={"penales", "resultado"})
    penales = None
    if d.penales is not None:
        penales = PenalesDestacado(
            local=tuple(Pateador(**p.model_dump()) for p in d.penales.local),
            visitante=tuple(Pateador(**p.model_dump()) for p in d.penales.visitante),
            fuente=d.penales.fuente,
            nota=d.penales.nota,
        )
    resultado = ResultadoDestacado(**d.resultado.model_dump()) if d.resultado else None
    return PartidoDestacado(**datos, penales=penales, resultado=resultado)
