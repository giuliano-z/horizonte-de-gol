"""Comando `pipeline` - RF-013 (pipeline completo para un fixture)."""

import typer

app = typer.Typer(help="Ejecuta el pipeline completo (Capas 0-3) para un fixture (RF-013).")


@app.command()
def correr(
    fixture: str = typer.Argument(..., help="Archivo JSON/YAML con la definicion del torneo."),
    config: str = typer.Option("config/default.yaml", help="Archivo de configuracion."),
) -> None:
    """Para cada partido del FIXTURE: P(W)/P(D)/P(L), scoreline y desglose;
    al final, el resumen agregado del torneo (RF-012).

    Ejemplo:

        horizonte-de-gol pipeline correr data/mundial2026.json
    """
    raise NotImplementedError("TODO RF-013")
