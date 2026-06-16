"""Comando `backtest` - RF-014 (evaluacion por capas)."""

import typer

app = typer.Typer(help="Evalua el pipeline sobre un test set por configuracion de capas (RF-014).")


@app.command()
def correr(
    test_set: str = typer.Argument(..., help="CSV con el test set (resultado conocido)."),
    config: str = typer.Option("config/default.yaml", help="Archivo de configuracion."),
) -> None:
    """Genera un reporte de accuracy/Brier/Log-Loss para el nivel_maximo_capa de CONFIG.

    Ejemplo:

        horizonte-de-gol backtest correr data/test_set.csv --config config/capa0.yaml
    """
    raise NotImplementedError("TODO RF-014")
