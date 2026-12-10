"""
Entidades para la selección de clasificados (ADR-004).
RF-010: SimuladorGrupos → selección de mejores terceros.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

from horizonte_de_gol.domain.entities.equipo import Equipo


@dataclass
class PosicionGrupo:
    """
    Resultado de un equipo al finalizar la fase de grupos en una
    simulación. Contiene todos los campos necesarios para aplicar
    los criterios de desempate de mejores terceros.
    """

    equipo: Equipo
    grupo: str  # Identificador del grupo, ej. "A", "B", ..., "L"
    posicion: int  # 1, 2, 3 o 4 — posición final en el grupo
    puntos: int
    diferencia_goles: int
    goles_a_favor: int
    tarjetas: int  # suma ponderada (amarilla=1, roja=3) para fair play


@dataclass(frozen=True)
class CriterioClasificacion:
    """
    Define qué equipos clasifican y cómo se desempatan los mejores terceros.
    Construido desde el JSON/YAML del torneo al iniciar.

    Ejemplo para Mundial 2026:
        primeros=12, segundos=12, mejores_terceros=8,
        criterios_desempate=["puntos", "diferencia_goles",
                             "goles_a_favor", "tarjetas", "sorteo"]
    """

    primeros: int
    segundos: int
    mejores_terceros: int  # 0 si el formato no incluye mejores terceros
    criterios_desempate: tuple[str, ...] = (
        "puntos",
        "diferencia_goles",
        "goles_a_favor",
        "tarjetas",
        "sorteo",
    )

    # Valores permitidos para criterios_desempate:
    CRITERIOS_VALIDOS: ClassVar[frozenset[str]] = frozenset(
        {
            "puntos",
            "diferencia_goles",
            "goles_a_favor",
            "tarjetas",
            "sorteo",
        }
    )

    def __post_init__(self) -> None:
        invalidos = set(self.criterios_desempate) - self.CRITERIOS_VALIDOS
        if invalidos:
            raise ValueError(
                f"Criterios de desempate inválidos: {invalidos}. "
                f"Permitidos: {self.CRITERIOS_VALIDOS}"
            )
        if self.mejores_terceros > 0 and (
            not self.criterios_desempate or self.criterios_desempate[-1] != "sorteo"
        ):
            raise ValueError(
                "Si mejores_terceros > 0, 'sorteo' debe ser el último "
                "criterio de desempate para garantizar determinismo."
            )


@dataclass
class ResultadoClasificacion:
    """
    Output de ClassificationEngine para una simulación concreta.
    """

    primeros: list[Equipo]  # ordenados: 1ro_GrupoA, 1ro_GrupoB, ...
    segundos: list[Equipo]
    mejores_terceros: list[Equipo]  # vacío si CriterioClasificacion.mejores_terceros == 0

    # Mapa posición en bracket → equipo, ej. "1A" → Equipo("Argentina")
    # Necesario para RF-011 (SimuladorBracket)
    posiciones_bracket: dict[str, Equipo] = field(default_factory=dict)

    @property
    def clasificados(self) -> list[Equipo]:
        """Todos los clasificados en orden: 1ros, 2dos, mejores terceros."""
        return self.primeros + self.segundos + self.mejores_terceros
