"""Capa 3 - resumen agregado por equipo. RF-012."""

from horizonte_de_gol.domain.entities import ProbabilidadesEquipo


def resumen_torneo(
    resultado_grupos: dict[str, dict[str, float]],
    resultado_bracket: dict[str, dict[str, float]],
) -> list[ProbabilidadesEquipo]:
    """TODO RF-012.

    Consolidar las salidas de RF-010 + RF-011 en una tabla
    equipo -> ProbabilidadesEquipo, ordenable por cualquier columna.
    """
    raise NotImplementedError
