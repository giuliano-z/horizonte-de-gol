"""Comando `elo` - RF-001 (estimacion de ratings Elo)."""

import time
from pathlib import Path

import typer

from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_historico
from horizonte_de_gol.infrastructure.persistence.ratings_store import cargar_ratings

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

        horizonte-de-gol elo calcular data/raw/international_results.csv
    """
    # Validar que el archivo existe
    if not historico.exists():
        typer.echo(f"Error: el archivo '{historico}' no existe.", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"Procesando {historico}...")

    # Cargar configuracion por defecto
    config = cargar_configuracion(Path("config/default.yaml")).capa0

    # Cargar dataset (incluyendo partidos futuros sin resultado)
    df = cargar_historico(historico, incluir_sin_resultado=True)
    # Filtrar solo partidos jugados para Elo
    df_jugados = df.dropna(subset=["goles_local", "goles_visitante"])
    typer.echo(f"Partidos cargados: {len(df)} ({len(df_jugados)} jugados)")

    # Instanciar y ejecutar estimador
    estimador = EstimadorElo(config=config, salida=salida)

    t0 = time.perf_counter()
    estimador.estimar(df_jugados)
    dt = time.perf_counter() - t0

    # Leer los ratings recien persistidos
    ratings, _ = cargar_ratings(salida)

    equipos_unicos = len(ratings)
    typer.echo(f"Equipos unicos: {equipos_unicos}")

    # Top 10 por rating descendente
    top = sorted(ratings.items(), key=lambda kv: -kv[1])[:10]
    typer.echo("Top 10 (rating descendente):")
    typer.echo(f"{'#':>3s}  {'Equipo':<30s} {'Rating':>8s}")
    typer.echo("-" * 44)
    for i, (equipo, rating) in enumerate(top, start=1):
        typer.echo(f"{i:3d}  {equipo.nombre:<30s} {rating:8.2f}")

    typer.echo(f"Ratings persistidos en {salida} ({equipos_unicos} entradas).")
    typer.echo(f"Tiempo total: {dt:.2f}s")
