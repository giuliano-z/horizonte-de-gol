"""Partido - entidad de dominio. RF-001/002."""

from dataclasses import dataclass
from datetime import date
from enum import Enum

from horizonte_de_gol.domain.entities.equipo import Equipo


class TipoSede(str, Enum):
    """Tipo de sede del partido (RF-001: ajuste de ventaja de local)."""

    LOCAL = "local"
    VISITANTE = "visitante"
    NEUTRAL = "neutral"


@dataclass(frozen=True)
class Partido:
    """Un partido entre dos equipos en una fecha y sede determinadas."""

    equipo_local: Equipo
    equipo_visitante: Equipo
    fecha: date
    tipo_sede: TipoSede
    goles_local: int | None = None
    goles_visitante: int | None = None

    @property
    def jugado(self) -> bool:
        return self.goles_local is not None and self.goles_visitante is not None
