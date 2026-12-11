"""Comando `datos` - importa datasets externos al formato del historico (ADR-013)."""

from pathlib import Path

import typer

from horizonte_de_gol.cli._comun import exigir_archivo, salir_con_error
from horizonte_de_gol.infrastructure.data_loaders.football_data import (
    FootballDataInvalidoError,
    importar_football_data,
)

app = typer.Typer(help="Importa datasets externos al formato del historico.")

RUTA_CLUBES_ARGENTINA = Path("data/raw/clubes/argentina.csv")


@app.command("importar-football-data")
def importar(
    origen: Path = typer.Argument(..., help="CSV descargado de football-data.co.uk."),
    salida: Path = typer.Option(RUTA_CLUBES_ARGENTINA, help="Donde escribir el historico."),
    zona: str = typer.Option(
        "America/Argentina/Buenos_Aires", help="Zona horaria del pais de la liga."
    ),
) -> None:
    """Convierte un CSV de football-data.co.uk (p. ej. new/ARG.csv) y descarta las cuotas.

    Ejemplo:

        horizonte-de-gol datos importar-football-data ARG.csv
    """
    exigir_archivo(origen, "el CSV de origen")
    try:
        filas = importar_football_data(origen, salida, zona)
    except FootballDataInvalidoError as e:
        salir_con_error(f"CSV de origen invalido: {e}")
    except OSError as e:
        salir_con_error(f"no se pudo escribir '{salida}': {e}")
    typer.echo(f"{filas} partidos en {salida}")
