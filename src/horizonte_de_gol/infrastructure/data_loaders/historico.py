"""Carga y validacion de datasets historicos. RF-001, RNF-009."""

from pathlib import Path

import pandas as pd

COLUMNAS_REQUERIDAS = [
    "fecha",
    "equipo_local",
    "equipo_visitante",
    "goles_local",
    "goles_visitante",
    "tipo_sede",
]


def cargar_historico(path: Path) -> pd.DataFrame:
    """Carga un CSV de partidos historicos y valida su esquema (RNF-009).

    TODO: validar tipos y nulos en campos clave; si el esquema no coincide
    con COLUMNAS_REQUERIDAS, rechazar con un mensaje de error especifico
    (no fallar silenciosamente - criterio de aceptacion de RNF-009).
    """
    raise NotImplementedError
