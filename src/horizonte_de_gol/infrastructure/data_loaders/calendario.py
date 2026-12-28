"""Carga del calendario de un torneo para los pronosticos automaticos (RF-023, ADR-014)."""

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

from horizonte_de_gol.domain.entities import PrediccionWDL, TipoSede
from horizonte_de_gol.domain.pronosticos.calendario import (
    Cruce,
    Exclusion,
    Fase,
    ResultadoCargado,
    Tanda,
    Torneo,
)

ID = r"^[a-z0-9]+(-[a-z0-9]+)*$"
URL = r"^https://\S+$"


class CalendarioInvalidoError(ValueError):
    """El calendario no existe, no es YAML valido o no respeta el esquema."""


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _TandaSchema(_Estricto):
    id: str = Field(pattern=ID, max_length=40)
    nombre: str = Field(min_length=1, max_length=40)
    fecha: date
    fase: Fase
    sede: Literal["local", "neutral"]
    partidos: list[tuple[str, str]] = Field(min_length=1)


class _ReferenciaSchema(_Estricto):
    local: int = Field(gt=0)
    empate: int = Field(gt=0)
    visitante: int = Field(gt=0)


class _ResultadoSchema(_Estricto):
    tanda: str
    partido: tuple[str, str]
    fecha: date
    goles: tuple[int, int]
    fuente: str = Field(pattern=URL)
    detalle: str | None = Field(default=None, max_length=120)


class _ExclusionSchema(_Estricto):
    tanda: str
    partido: tuple[str, str]
    motivo: str = Field(min_length=1, max_length=120)
    fuente: str = Field(pattern=URL)


class _TorneoSchema(_Estricto):
    id: str = Field(pattern=ID, max_length=40)
    nombre: str = Field(min_length=1, max_length=60)
    torneo_fuente: str = Field(min_length=1)
    desde: date
    hasta: date
    fuentes: list[str] = Field(min_length=1)
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    referencia_historica: _ReferenciaSchema
    tandas: list[_TandaSchema] = Field(min_length=1)
    resultados: list[_ResultadoSchema]
    excluidos: list[_ExclusionSchema]


def cargar_calendario(path: Path, clubes: frozenset[str]) -> Torneo:
    """Lee y valida un calendario; `clubes` son los nombres que conoce el dataset.

    Raises:
        CalendarioInvalidoError: archivo ausente, YAML roto, esquema o coherencia invalidos, o
            un club que no esta en `clubes`.
    """
    try:
        s = _TorneoSchema.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        r = s.referencia_historica
        total = r.local + r.empate + r.visitante
        torneo = Torneo(
            id=s.id,
            nombre=s.nombre,
            torneo_fuente=s.torneo_fuente,
            desde=s.desde,
            hasta=s.hasta,
            config_sha256=s.config_sha256,
            referencia_historica=PrediccionWDL(
                p_w=r.local / total, p_d=r.empate / total, p_l=r.visitante / total
            ),
            tandas=tuple(
                Tanda(
                    id=t.id,
                    nombre=t.nombre,
                    fecha=t.fecha,
                    fase=t.fase,
                    sede=TipoSede(t.sede),
                    cruces=tuple(Cruce(*p) for p in t.partidos),
                )
                for t in s.tandas
            ),
            resultados=tuple(
                ResultadoCargado(
                    tanda=x.tanda,
                    cruce=Cruce(*x.partido),
                    fecha=x.fecha,
                    goles_local=x.goles[0],
                    goles_visitante=x.goles[1],
                    fuente=x.fuente,
                    detalle=x.detalle,
                )
                for x in s.resultados
            ),
            excluidos=tuple(
                Exclusion(x.tanda, Cruce(*x.partido), x.motivo, x.fuente) for x in s.excluidos
            ),
        )
    except FileNotFoundError:
        raise CalendarioInvalidoError(f"no existe el calendario '{path}'") from None
    except (yaml.YAMLError, ValueError) as e:  # ValidationError es un ValueError
        raise CalendarioInvalidoError(f"calendario invalido en '{path}': {e}") from e
    nombrados = {c for t in torneo.tandas for cruce in t.cruces for c in cruce.pareja}
    if desconocidos := sorted(nombrados - clubes):
        raise CalendarioInvalidoError(f"'{path}' nombra clubes desconocidos: {desconocidos}")
    return torneo


def cargar_calendarios(carpeta: Path, clubes: frozenset[str]) -> tuple[Torneo, ...]:
    """Todos los calendarios de `carpeta`, por fecha de inicio.

    Raises:
        CalendarioInvalidoError: si no hay ninguno, alguno es invalido o dos repiten el id.
    """
    torneos = [cargar_calendario(p, clubes) for p in sorted(carpeta.glob("*.yaml"))]
    if not torneos:
        raise CalendarioInvalidoError(f"no hay calendarios en '{carpeta}'")
    if len({t.id for t in torneos}) != len(torneos):
        raise CalendarioInvalidoError(f"'{carpeta}' tiene dos calendarios con el mismo id")
    return tuple(sorted(torneos, key=lambda t: t.desde))
