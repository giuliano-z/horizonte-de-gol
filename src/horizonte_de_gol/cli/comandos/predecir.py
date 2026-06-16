"""Comando `predecir` - RF-002/004/009 (prediccion de un partido)."""

import typer

app = typer.Typer(help="Predice W/D/L para un partido (RF-002/004/009).")


@app.command()
def partido(
    local: str = typer.Argument(..., help="Nombre del equipo local."),
    visitante: str = typer.Argument(..., help="Nombre del equipo visitante."),
    config: str = typer.Option("config/default.yaml", help="Archivo de configuracion."),
) -> None:
    """Predice P(W)/P(D)/P(L) para LOCAL vs VISITANTE con el desglose de factores activos.

    Ejemplo:

        horizonte-de-gol predecir partido "River Plate" "Boca Juniors"
    """
    raise NotImplementedError("TODO RF-002/004/009")
