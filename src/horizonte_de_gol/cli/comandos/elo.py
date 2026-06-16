"""Comando `elo` - RF-001 (estimacion de ratings Elo)."""

from pathlib import Path

import typer

app = typer.Typer(help="Calcula y persiste ratings Elo a partir de un historico (RF-001).")


@app.command()
def calcular(
    historico: Path = typer.Argument(..., help="CSV con el historico de partidos."),
    salida: Path = typer.Option(
        Path("data/artifacts/ratings.json"), help="Donde guardar los ratings."
    ),
) -> None:
    """Calcula ratings Elo (K=32, ventaja local +100) y los guarda en SALIDA.

    Ejemplo:

        horizonte-de-gol elo calcular data/historico.csv
    """
    raise NotImplementedError("TODO RF-001")
