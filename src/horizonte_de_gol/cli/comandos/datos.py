"""Comando `datos` - importa datasets externos al formato del historico (ADR-014)."""

from pathlib import Path

import typer

from horizonte_de_gol.cli._comun import salir_con_error
from horizonte_de_gol.infrastructure.data_loaders.futbol_argentino import (
    FutbolArgentinoInvalidoError,
    importar_futbol_argentino,
)

app = typer.Typer(help="Importa datasets externos al formato del historico.")

RUTA_CLUBES_ARGENTINA = Path("data/raw/clubes/argentina.csv")


@app.command("importar-futbol-argentino")
def importar(
    origen: Path = typer.Argument(..., help="Carpeta `data/` de futbol-argentino-data."),
    salida: Path = typer.Option(RUTA_CLUBES_ARGENTINA, help="Donde escribir el historico."),
) -> None:
    """Convierte los partidos de Primera de futbol-argentino-data (CC BY-SA 4.0).

    Ejemplo:

        horizonte-de-gol datos importar-futbol-argentino ../futbol-argentino-data/data
    """
    try:
        r = importar_futbol_argentino(origen, salida)
    except FutbolArgentinoInvalidoError as e:
        salir_con_error(f"origen invalido: {e}")
    except FileNotFoundError as e:
        salir_con_error(str(e))
    except OSError as e:
        salir_con_error(f"no se pudo escribir '{salida}': {e}")
    typer.echo(f"{len(r.partidos)} partidos en {salida}")
    typer.echo(
        f"Afuera: {r.excluidos_por_fuente} por sumar otra fuente, "
        f"{r.excluidos_por_estado} suspendidos o definidos por escritorio"
    )
