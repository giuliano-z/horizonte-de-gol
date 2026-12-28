"""Esquema de `historial.json`, el unico archivo del registro que lee la web (RF-025, R19)."""

from datetime import date
from typing import Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from horizonte_de_gol.domain.pronosticos.puntaje import Estado


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Probabilidad = Field(ge=0, le=1)
Texto = Field(min_length=1, max_length=120)
Url = Field(pattern=r"^https://\S+$", max_length=500)


class PronosticoH(_Estricto):
    p_local: float = Probabilidad
    p_empate: float = Probabilidad
    p_visitante: float = Probabilidad
    goles_local: float = Field(gt=0, lt=20)
    goles_visitante: float = Field(gt=0, lt=20)
    marcador: tuple[int, int]
    pocos_datos: list[str]


class ResultadoH(_Estricto):
    fecha: date
    goles_local: int = Field(ge=0)
    goles_visitante: int = Field(ge=0)
    detalle: str | None = Field(max_length=120)
    fuente: str | None = Url


class ExclusionH(_Estricto):
    motivo: str = Texto
    fuente: str = Url


class PartidoH(_Estricto):
    local: str = Texto
    visitante: str = Texto
    estado: Estado
    pronostico: PronosticoH | None
    resultado: ResultadoH | None
    acierto: bool | None
    exclusion: ExclusionH | None


class TandaH(_Estricto):
    id: str = Field(pattern=r"^[a-z0-9-]+$", max_length=40)
    nombre: str = Texto
    fecha: date
    neutral: bool
    estado: Literal["publicada", "no_publicada", "por_publicar"]
    publicado: AwareDatetime | None
    archivo: str | None = Field(pattern=r"^pronosticos/[a-z0-9-]+/[a-z0-9-]+\.json$")
    datos_hasta: date | None
    partidos: list[PartidoH]

    @model_validator(mode="after")
    def _publicada_completa(self) -> Self:
        completa = None not in (self.publicado, self.archivo, self.datos_hasta)
        if self.estado == "publicada" and not completa:
            raise ValueError("una tanda publicada lleva hora, archivo y fecha de los datos")
        return self


class TorneoH(_Estricto):
    id: str = Field(pattern=r"^[a-z0-9-]+$", max_length=40)
    nombre: str = Texto
    tandas: list[TandaH]


class PuntajeH(_Estricto):
    aciertos: int = Field(ge=0)
    log_loss: float = Field(ge=0)
    brier: float = Field(ge=0, le=2)


class ResumenH(_Estricto):
    n_partidos: int = Field(ge=1)
    modelo: PuntajeH
    historica: PuntajeH
    aciertos_local: int = Field(ge=0)


class HistorialH(_Estricto):
    esquema: Literal[1]
    resumen: ResumenH | None
    torneos: list[TorneoH]
