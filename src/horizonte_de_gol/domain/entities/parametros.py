"""Parametros entrenados de cada capa (artefactos ya cargados). ADR-006.

Son dataclasses inmutables: infraestructura las construye a partir de los JSON
persistidos y el composition root se las pasa a PipelineBuilder. El dominio
nunca lee los archivos.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType

from horizonte_de_gol.domain.entities.equipo import Equipo

D_MINIMO_ESPERADO = 0.15
D_MAXIMO_ESPERADO = 0.50


@dataclass(frozen=True)
class ParametrosCapa0:
    """Ratings Elo + propension al empate d calibrada (RF-001/002).

    Todos los campos son obligatorios: un predictor sin ratings o sin d
    calibrado no puede producir una prediccion valida (constitucion §2).
    """

    ratings: Mapping[Equipo, float]
    d: float
    ventaja_local: float
    rating_inicial: float

    def __post_init__(self) -> None:
        # Copia de solo lectura: validado una vez, no se puede mutar despues.
        object.__setattr__(self, "ratings", MappingProxyType(dict(self.ratings)))
        if not 0.0 < self.d < 1.0:
            raise ValueError(f"d debe estar en (0, 1), recibido {self.d!r}")
        if not math.isfinite(self.ventaja_local) or self.ventaja_local < 0:
            raise ValueError(
                f"ventaja_local debe ser finita y >= 0, recibido {self.ventaja_local!r}"
            )
        if not math.isfinite(self.rating_inicial) or self.rating_inicial <= 0:
            raise ValueError(f"rating_inicial debe ser > 0, recibido {self.rating_inicial!r}")
        for equipo, rating in self.ratings.items():
            if not math.isfinite(rating) or rating <= 0:
                raise ValueError(f"rating invalido para {equipo.nombre}: {rating!r}")

    def rating_de(self, equipo: Equipo) -> float:
        """RF-001: un equipo sin partidos tiene el rating inicial, sin error."""
        return self.ratings.get(equipo, self.rating_inicial)

    def conoce(self, equipo: Equipo) -> bool:
        return equipo in self.ratings


@dataclass(frozen=True)
class ResultadoCalibracionD:
    """Salida de la calibracion rolling de d (RF-002)."""

    d_calibrado: float
    log_loss_final: float
    n_partidos_training: int
    n_partidos_clampeados: int
    porcentaje_clampeados: float
    iteraciones: int
    fecha_corte: date

    def como_dict(self) -> dict[str, float | int | str]:
        return {
            "d_calibrado": self.d_calibrado,
            "log_loss_final": self.log_loss_final,
            "n_partidos_training": self.n_partidos_training,
            "n_partidos_clampeados": self.n_partidos_clampeados,
            "porcentaje_clampeados": self.porcentaje_clampeados,
            "iteraciones": self.iteraciones,
            "fecha_corte": self.fecha_corte.isoformat(),
        }


@dataclass(frozen=True)
class ArtefactosModelo:
    """Todo lo entrenado que necesita PipelineBuilder (ADR-006).

    Capa 0 siempre es obligatoria. Las capas superiores se agregan en sus RF;
    PipelineBuilder falla explicitamente si el nivel pedido necesita una que
    no esta.
    """

    capa0: ParametrosCapa0
