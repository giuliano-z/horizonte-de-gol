"""ResultadoSimulacion - salidas de Capa 3 (Monte Carlo). RF-010/011/012.

TODO (F3): la forma final depende del formato de fixture/torneo (JSON/YAML,
SRS S6) que todavia no esta definido. Placeholder deliberado (Axioma 3).
"""

from dataclasses import dataclass

from horizonte_de_gol.domain.entities.equipo import Equipo


@dataclass(frozen=True)
class ProbabilidadesEquipo:
    """Resumen agregado por equipo (RF-012)."""

    equipo: Equipo
    p_clasifica: float
    p_octavos: float
    p_cuartos: float
    p_semis: float
    p_final: float
    p_campeon: float
