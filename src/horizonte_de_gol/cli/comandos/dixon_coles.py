"""Comando `dixon-coles` - RF-003 (estimacion de parametros de ataque/defensa)."""

import json
import sys
import time
from pathlib import Path

import typer

from horizonte_de_gol.cli._comun import (
    RUTA_CONFIG,
    RUTA_DATASET,
    RUTA_DIXON_COLES,
    exigir_archivo,
    parsear_fecha,
    salir_con_error,
)
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.domain.layers.capa1_dixon_coles.estimador import EstimadorDixonColes
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.infrastructure.persistence.dixon_coles_store import (
    guardar_parametros_capa1,
)

app = typer.Typer(help="Estima ataque/defensa por equipo con Dixon-Coles (RF-003).")


@app.command()
def estimar(
    fecha_corte: str = typer.Option(
        ...,
        "--fecha-corte",
        help="Fecha de referencia: se usan solo partidos anteriores (AAAA-MM-DD).",
    ),
    dataset: Path = typer.Option(RUTA_DATASET, help="CSV con el historico de partidos."),
    salida: Path = typer.Option(RUTA_DIXON_COLES, help="Donde guardar los parametros."),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Estima alpha/beta por equipo y rho/gamma globales, y los guarda en SALIDA.

    Recalcula el Elo hasta la fecha de corte para el prior de los equipos con
    pocos partidos, asi no depende de un ratings.json con otra fecha.

    Ejemplo:

        horizonte-de-gol dixon-coles estimar --fecha-corte 2026-06-11
    """
    exigir_archivo(dataset, "el dataset")
    fecha = parsear_fecha(fecha_corte, "--fecha-corte")
    cfg = cargar_configuracion(config)
    try:
        df = cargar_partidos_jugados(dataset)
        previos = df[df["fecha"] < fecha]
        ratings = EstimadorElo(cfg.capa0).estimar(previos)
        t0 = time.perf_counter()
        parametros, diagnostico = EstimadorDixonColes(
            cfg.capa1, ratings, cfg.capa0.rating_inicial, fecha
        ).estimar(previos)
        dt = time.perf_counter() - t0
    except (ValueError, RuntimeError) as e:
        salir_con_error(f"estimacion Dixon-Coles: {e}")
    try:
        guardar_parametros_capa1(salida, parametros, diagnostico)
    except OSError as e:
        salir_con_error(f"no se pudo guardar '{salida}': {e}")

    resumen = {
        **diagnostico.como_dict(),
        "intercepto": round(parametros.intercepto, 4),
        "gamma": round(parametros.gamma, 4),
        "rho": round(parametros.rho, 4),
        "segundos": round(dt, 2),
        "salida": str(salida),
    }
    json.dump(resumen, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
