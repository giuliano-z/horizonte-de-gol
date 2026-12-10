"""Capa 3 - resumen por equipo (RF-012)."""

from collections.abc import Sequence

from horizonte_de_gol.domain.entities.resultado_simulacion import (
    COLUMNAS_RESUMEN,
    ProbabilidadesEquipo,
)


def ordenar_resumen(
    filas: Sequence[ProbabilidadesEquipo], columna: str = "p_campeon", descendente: bool = True
) -> list[ProbabilidadesEquipo]:
    """Ordena por una columna; los empates se desempatan por nombre (orden estable y legible).

    Raises:
        ValueError: si la columna no es una de COLUMNAS_RESUMEN.
    """
    if columna not in COLUMNAS_RESUMEN:
        raise ValueError(f"Columna '{columna}' invalida. Opciones: {', '.join(COLUMNAS_RESUMEN)}")
    signo = -1.0 if descendente else 1.0
    return sorted(filas, key=lambda f: (signo * float(getattr(f, columna)), f.equipo.nombre))
