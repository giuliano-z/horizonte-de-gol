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

    @model_validator(mode="after")
    def _distintos(self) -> "_DestacadoSchema":
        if self.local == self.visitante:
            raise ValueError("local y visitante tienen que ser distintos")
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
    return tuple(PartidoDestacado(**d.model_dump()) for d in archivo.destacados)
