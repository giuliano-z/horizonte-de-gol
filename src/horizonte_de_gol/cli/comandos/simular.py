"""Comando `simular` - RF-010/011/012 (Monte Carlo de torneo)."""

import typer

app = typer.Typer(help="Corre la simulacion Monte Carlo de un torneo (RF-010/011/012).")


@app.command()
def torneo(
    fixture: str = typer.Argument(..., help="Archivo JSON/YAML con la definicion del torneo."),
    config: str = typer.Option("config/default.yaml", help="Archivo de configuracion."),
) -> None:
    """Simula fase de grupos + bracket eliminatorio y devuelve el resumen por equipo (RF-012).

    Ejemplo:

        horizonte-de-gol simular torneo data/mundial2026.json --config config/default.yaml
    """
    raise NotImplementedError("TODO RF-010/011/012")
