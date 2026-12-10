"""Comando `capa2` - calibracion de los coeficientes de los factores (RF-005/006/007)."""

import json
import sys
import time
from pathlib import Path

import typer

from horizonte_de_gol.cli._comun import (
    RUTA_CAPA2,
    RUTA_CONFIG,
    RUTA_DATASET,
    exigir_archivo,
    parsear_fecha,
    salir_con_error,
)
from horizonte_de_gol.domain.layers.capa2_factores.calibrador import calibrar_coeficientes
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.infrastructure.persistence.capa2_store import guardar_parametros_capa2

app = typer.Typer(help="Calibra los factores circunstanciales de la Capa 2 (RF-005 a RF-009).")


@app.command()
def calibrar(
    fecha_corte: str = typer.Option(
        ..., "--fecha-corte", help="Se usan solo partidos anteriores (AAAA-MM-DD)."
    ),
    dataset: Path = typer.Option(RUTA_DATASET, help="CSV con el historico de partidos."),
    salida: Path = typer.Option(RUTA_CAPA2, help="Donde guardar los coeficientes."),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Calibra un coeficiente por factor activo minimizando el log-loss fuera de muestra.

    Usa los partidos de la ventana previa al corte (730 dias por defecto), cada
    uno predicho con una base Dixon-Coles estimada solo con datos anteriores.

    Ejemplo:

        horizonte-de-gol capa2 calibrar --fecha-corte 2026-06-11
    """
    exigir_archivo(dataset, "el dataset")
    fecha = parsear_fecha(fecha_corte, "--fecha-corte")
    cfg = cargar_configuracion(config)
    try:
        t0 = time.perf_counter()
        parametros, diagnostico = calibrar_coeficientes(
            cargar_partidos_jugados(dataset), cfg, fecha
        )
        dt = time.perf_counter() - t0
    except (ValueError, RuntimeError) as e:
        salir_con_error(f"calibracion de Capa 2: {e}")
    try:
        guardar_parametros_capa2(salida, parametros, diagnostico)
    except OSError as e:
        salir_con_error(f"no se pudo guardar '{salida}': {e}")

    resumen = {
        **diagnostico.como_dict(),
        "coeficientes": {k: round(v, 4) for k, v in sorted(parametros.coeficientes.items())},
        "segundos": round(dt, 2),
        "salida": str(salida),
    }
    json.dump(resumen, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
