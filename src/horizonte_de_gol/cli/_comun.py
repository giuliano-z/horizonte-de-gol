"""Utilidades compartidas por los comandos de la CLI (composition root)."""

from datetime import date
from pathlib import Path
from typing import NoReturn

import typer

RUTA_CONFIG = Path("config/default.yaml")
RUTA_DATASET = Path("data/raw/international_results.csv")
RUTA_RATINGS = Path("data/artifacts/ratings.json")
RUTA_DIXON_COLES = Path("data/artifacts/dixon_coles.json")
RUTA_CAPA2 = Path("data/artifacts/capa2.json")


def salir_con_error(mensaje: str) -> NoReturn:
    """Imprime el error en stderr y termina con codigo 1 (nunca falla en silencio)."""
    typer.echo(f"Error: {mensaje}", err=True)
    raise typer.Exit(code=1)


def imprimir_avisos(avisos: list[str]) -> None:
    """Avisos por stderr (no cortan la ejecucion)."""
    for aviso in avisos:
        typer.echo(f"Aviso: {aviso}", err=True)


def exigir_archivo(path: Path, descripcion: str) -> None:
    if not path.exists():
        salir_con_error(f"no existe {descripcion} '{path}'.")


def parsear_fecha(valor: str, opcion: str) -> date:
    try:
        return date.fromisoformat(valor)
    except ValueError:
        salir_con_error(f"{opcion} debe tener formato AAAA-MM-DD, recibido '{valor}'.")
