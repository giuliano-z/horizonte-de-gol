"""Comando `elo` - RF-001 (estimacion de ratings Elo) y RF-002 (calibracion de d)."""

import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import typer

from horizonte_de_gol.cli._comun import (
    RUTA_CONFIG,
    RUTA_DATASET,
    RUTA_RATINGS,
    exigir_archivo,
    parsear_fecha,
    salir_con_error,
)
from horizonte_de_gol.domain.layers.capa0_elo.calibrador import calibrar_d
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.infrastructure.persistence.ratings_store import (
    guardar_calibracion,
    guardar_ratings,
)

app = typer.Typer(help="Calcula ratings Elo (RF-001) y calibra la propension al empate d (RF-002).")


@app.command()
def calcular(
    historico: Path = typer.Argument(RUTA_DATASET, help="CSV con el historico de partidos."),
    salida: Path = typer.Option(RUTA_RATINGS, help="Donde guardar los ratings."),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
    fecha_corte: str | None = typer.Option(
        None, "--fecha-corte", help="Usar solo partidos anteriores a esta fecha (AAAA-MM-DD)."
    ),
) -> None:
    """Calcula ratings Elo (K y ventaja local de CONFIG) y los guarda en SALIDA.

    El artefacto queda sin d calibrado: correr despues `elo calibrar`.

    Ejemplo:

        horizonte-de-gol elo calcular data/raw/international_results.csv --fecha-corte 2026-06-11
    """
    exigir_archivo(historico, "el dataset")
    cfg = cargar_configuracion(config).capa0
    df = cargar_partidos_jugados(historico)
    if fecha_corte is not None:
        corte = parsear_fecha(fecha_corte, "--fecha-corte")
        df = df[df["fecha"] < corte]
        datos_hasta = corte
    else:
        datos_hasta = df["fecha"].max() + timedelta(days=1) if len(df) else date.min
    typer.echo(f"Partidos jugados a procesar: {len(df)}")

    t0 = time.perf_counter()
    ratings = EstimadorElo(cfg).estimar(df)
    dt = time.perf_counter() - t0
    guardar_ratings(salida, ratings, d_calibrado=None, datos_hasta=datos_hasta)

    typer.echo(f"Equipos: {len(ratings)}")
    typer.echo("Top 10 (rating descendente):")
    typer.echo(f"{'#':>3s}  {'Equipo':<30s} {'Rating':>8s}")
    typer.echo("-" * 44)
    top = sorted(ratings.items(), key=lambda kv: -kv[1])[:10]
    for i, (equipo, rating) in enumerate(top, start=1):
        typer.echo(f"{i:3d}  {equipo.nombre:<30s} {rating:8.2f}")
    typer.echo(f"Ratings persistidos en {salida} ({len(ratings)} entradas, {dt:.2f}s).")
    typer.echo("Siguiente paso: horizonte-de-gol elo calibrar --fecha-corte AAAA-MM-DD")


@app.command()
def calibrar(
    fecha_corte: str = typer.Option(
        ..., "--fecha-corte", help="Fecha de corte del training (AAAA-MM-DD), excluida."
    ),
    ratings: Path = typer.Option(
        RUTA_RATINGS, "--ratings", help="JSON con ratings Elo (output de 'elo calcular')."
    ),
    dataset: Path = typer.Option(
        RUTA_DATASET, "--dataset", help="CSV con el historico de partidos."
    ),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Calibra el parametro d (propension al empate) sobre el training set.

    Calibracion rolling: cada partido del training se evalua con los ratings
    vigentes ANTES de ese partido. Imprime la metadata en JSON por stdout.

    Ejemplo:

        horizonte-de-gol elo calibrar --fecha-corte 2022-01-01
    """
    exigir_archivo(ratings, "el archivo de ratings")
    exigir_archivo(dataset, "el dataset")
    fecha = parsear_fecha(fecha_corte, "--fecha-corte")
    cfg = cargar_configuracion(config).capa0

    try:
        resultado = calibrar_d(cargar_partidos_jugados(dataset), cfg, fecha)
    except (ValueError, RuntimeError) as e:
        salir_con_error(f"calibracion: {e}")
    try:
        guardar_calibracion(ratings, resultado)
    except (OSError, ValueError, KeyError) as e:
        salir_con_error(f"no se pudo guardar la calibracion en '{ratings}': {e}")

    json.dump(resultado.como_dict(), sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
