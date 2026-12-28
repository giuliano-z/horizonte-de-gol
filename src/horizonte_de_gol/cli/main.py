"""CLI principal de Horizonte de Gol. RF-013/014, RNF-007, ADR-003 S5."""

import typer

from horizonte_de_gol.cli.comandos import (
    backtest,
    capa2,
    datos,
    dixon_coles,
    elo,
    pipeline,
    predecir,
    registro,
    simular,
)

app = typer.Typer(
    name="horizonte-de-gol",
    help="Motor de prediccion de resultados deportivos (Elo + Dixon-Coles + Monte Carlo).",
)

app.add_typer(elo.app, name="elo")
app.add_typer(dixon_coles.app, name="dixon-coles")
app.add_typer(capa2.app, name="capa2")
app.add_typer(predecir.app, name="predecir")
app.add_typer(pipeline.app, name="pipeline")
app.add_typer(backtest.app, name="backtest")
app.add_typer(simular.app, name="simular")
app.add_typer(datos.app, name="datos")
app.add_typer(registro.app, name="registro")


if __name__ == "__main__":
    app()
