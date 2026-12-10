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


RHO_MAXIMO_ABSOLUTO = 0.5
"""Fuera de |rho| <= 0.5 la correccion de Dixon-Coles deja de tener sentido."""


@dataclass(frozen=True)
class ParametrosEquipoDC:
    """Ataque y defensa de un equipo en escala log (RF-003, ADR-007)."""

    alpha: float
    beta: float
    baja_confianza: bool
    """True si se derivo del Elo por tener menos partidos que el minimo (RF-003)."""
    n_partidos: int
    """Partidos del equipo dentro de la ventana de estimacion."""

    def __post_init__(self) -> None:
        if not (math.isfinite(self.alpha) and math.isfinite(self.beta)):
            raise ValueError(f"alpha/beta deben ser finitos, recibido {self.alpha}, {self.beta}")
        if self.n_partidos < 0:
            raise ValueError(f"n_partidos no puede ser negativo: {self.n_partidos}")


@dataclass(frozen=True)
class ParametrosCapa1:
    """Parametros Dixon-Coles entrenados (RF-003) que consume el predictor (RF-004).

    `por_defecto` se usa para un equipo que no aparece en `equipos` (ni en el
    Elo): es la regresion Elo -> (alpha, beta) evaluada en el rating inicial,
    siempre con baja confianza. Igual que en Capa 0, un equipo desconocido no
    rompe la prediccion pero queda marcado.
    """

    equipos: Mapping[Equipo, ParametrosEquipoDC]
    intercepto: float
    gamma: float
    rho: float
    por_defecto: ParametrosEquipoDC
    fecha_referencia: date

    def __post_init__(self) -> None:
        object.__setattr__(self, "equipos", MappingProxyType(dict(self.equipos)))
        for nombre, valor in (("intercepto", self.intercepto), ("gamma", self.gamma)):
            if not math.isfinite(valor):
                raise ValueError(f"{nombre} debe ser finito, recibido {valor!r}")
        if not (math.isfinite(self.rho) and abs(self.rho) <= RHO_MAXIMO_ABSOLUTO):
            raise ValueError(
                f"rho debe estar en [-{RHO_MAXIMO_ABSOLUTO}, {RHO_MAXIMO_ABSOLUTO}], "
                f"recibido {self.rho!r}"
            )
        if not self.por_defecto.baja_confianza:
            raise ValueError("los parametros por defecto siempre son de baja confianza")

    def de(self, equipo: Equipo) -> ParametrosEquipoDC:
        return self.equipos.get(equipo, self.por_defecto)

    def conoce(self, equipo: Equipo) -> bool:
        return equipo in self.equipos


@dataclass(frozen=True)
class DiagnosticoDixonColes:
    """Metadatos de la estimacion Dixon-Coles (RF-003), para auditar el ajuste."""

    log_verosimilitud: float
    n_partidos: int
    n_equipos_estimados: int
    n_equipos_baja_confianza: int
    iteraciones: int
    fecha_referencia: date

    def como_dict(self) -> dict[str, float | int | str]:
        return {
            "log_verosimilitud": self.log_verosimilitud,
            "n_partidos": self.n_partidos,
            "n_equipos_estimados": self.n_equipos_estimados,
            "n_equipos_baja_confianza": self.n_equipos_baja_confianza,
            "iteraciones": self.iteraciones,
            "fecha_referencia": self.fecha_referencia.isoformat(),
        }


@dataclass(frozen=True)
class ParametrosCapa2:
    """Coeficientes calibrados de los factores de Capa 2 (RF-005/006/007, ADR-008).

    delta_w = coeficiente * valor del factor; delta_l = -coeficiente * valor.
    """

    coeficientes: Mapping[str, float]
    fecha_corte: date

    def __post_init__(self) -> None:
        object.__setattr__(self, "coeficientes", MappingProxyType(dict(self.coeficientes)))
        for nombre, valor in self.coeficientes.items():
            if not math.isfinite(valor):
                raise ValueError(f"coeficiente de '{nombre}' no finito: {valor!r}")


@dataclass(frozen=True)
class DiagnosticoCapa2:
    """Metadatos de la calibracion de Capa 2: cuanto mejora el log-loss sobre la base."""

    log_loss_base: float
    log_loss_final: float
    n_partidos: int
    n_refits_base: int
    fecha_inicio: date
    fecha_corte: date

    def como_dict(self) -> dict[str, float | int | str]:
        return {
            "log_loss_base": self.log_loss_base,
            "log_loss_final": self.log_loss_final,
            "n_partidos": self.n_partidos,
            "n_refits_base": self.n_refits_base,
            "fecha_inicio": self.fecha_inicio.isoformat(),
            "fecha_corte": self.fecha_corte.isoformat(),
        }


@dataclass(frozen=True)
class ArtefactosModelo:
    """Todo lo entrenado que necesita PipelineBuilder (ADR-006).

    Capa 0 siempre es obligatoria. Las capas superiores son obligatorias como
    argumento pero pueden ser None: PipelineBuilder falla explicitamente si el
    nivel pedido necesita una que no esta.
    """

    capa0: ParametrosCapa0
    capa1: ParametrosCapa1 | None
    capa2: ParametrosCapa2 | None
