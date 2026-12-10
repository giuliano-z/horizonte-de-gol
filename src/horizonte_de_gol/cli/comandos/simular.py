"""Comando `simular` - RF-010/011/012 (Monte Carlo de torneo), ADR-009."""

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import typer

from horizonte_de_gol.cli._artefactos import cargar_artefactos
from horizonte_de_gol.cli._comun import (
    RUTA_CAPA2,
    RUTA_CONFIG,
    RUTA_DATASET,
    RUTA_DIXON_COLES,
    RUTA_RATINGS,
    exigir_archivo,
    salir_con_error,
)
from horizonte_de_gol.domain.entities import (
    COLUMNAS_RESUMEN,
    ArtefactosModelo,
    DefinicionTorneo,
    ParametrosCapa1,
    ResultadoTorneo,
)
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos
from horizonte_de_gol.domain.layers.capa3_montecarlo.resumen import ordenar_resumen
from horizonte_de_gol.domain.layers.capa3_montecarlo.simulador import SimuladorTorneo
from horizonte_de_gol.domain.pipeline.builder import PipelineBuilder
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
from horizonte_de_gol.infrastructure.data_loaders.fixture import (
    TorneoInvalidoError,
    cargar_torneo,
)
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.infrastructure.persistence.dixon_coles_store import cargar_parametros_capa1
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError

app = typer.Typer(help="Corre la simulacion Monte Carlo de un torneo (RF-010/011/012).")


@app.command()
def torneo(
    definicion: Path = typer.Argument(..., help="YAML con la definicion del torneo."),
    nivel: int = typer.Option(2, "--nivel", min=0, max=2, help="Capa del pipeline: 0, 1 o 2."),
    n: int | None = typer.Option(
        None, "--n", min=1, help="Cantidad de simulaciones (por defecto, la de la config)."
    ),
    seed: int | None = typer.Option(None, "--seed", help="Semilla (por defecto, la de la config)."),
    ordenar_por: str = typer.Option(
        "p_campeon", "--ordenar-por", help=f"Columna: {', '.join(COLUMNAS_RESUMEN)}."
    ),
    salida: Path | None = typer.Option(
        None, "--salida", help="Ademas de imprimirlo, guardar el JSON en este archivo."
    ),
    dataset: Path = typer.Option(RUTA_DATASET, help="Historico (forma, H2H y descanso)."),
    ratings: Path = typer.Option(RUTA_RATINGS, help="Artefacto de Capa 0."),
    parametros_dc: Path = typer.Option(
        RUTA_DIXON_COLES, "--dixon-coles", help="Artefacto de Capa 1 (siempre necesario)."
    ),
    coeficientes: Path = typer.Option(RUTA_CAPA2, "--capa2", help="Artefacto de Capa 2."),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Simula grupos + llave N veces y devuelve el resumen por equipo (RF-012).

    Cada partido se evalua con lo que se sabia al inicio del torneo: el
    historial se corta en la fecha de inicio. Si los artefactos se entrenaron
    con datos posteriores, avisa (no seria una prediccion previa honesta).

    Ejemplo:

        horizonte-de-gol simular torneo data/torneos/mundial_2026.yaml --n 100000 --seed 42
    """
    if ordenar_por not in COLUMNAS_RESUMEN:
        salir_con_error(f"--ordenar-por debe ser una de: {', '.join(COLUMNAS_RESUMEN)}.")
    exigir_archivo(dataset, "el dataset")
    try:
        torneo_def = cargar_torneo(definicion)
    except TorneoInvalidoError as e:
        salir_con_error(str(e))

    cfg = replace(cargar_configuracion(config), nivel_maximo_capa=nivel)
    try:
        artefactos = cargar_artefactos(cfg, ratings, parametros_dc, coeficientes)
        dc = artefactos.capa1 or cargar_parametros_capa1(parametros_dc)
        predictor = PipelineBuilder(cfg, artefactos).construir()
    except (ArtefactoNoDisponibleError, ValueError) as e:
        salir_con_error(str(e))
    _avisar_fuga(torneo_def, artefactos, dc)
    _avisar_desconocidos(torneo_def, dc)
    _avisar_sedes(torneo_def)

    jugados = cargar_partidos_jugados(dataset)
    historial = HistorialPartidos(
        jugados[jugados["fecha"] < torneo_def.fecha_inicio].reset_index(drop=True), cfg.capa2
    )
    n_sim = n if n is not None else cfg.n_simulaciones
    semilla = seed if seed is not None else cfg.seed
    inicio = time.perf_counter()
    try:
        simulador = SimuladorTorneo(torneo_def, predictor, dc, historial.contexto)
        resultado = simulador.simular(n_sim, semilla)
    except ValueError as e:
        salir_con_error(str(e))
    segundos = time.perf_counter() - inicio

    texto = json.dumps(
        _como_dict(resultado, nivel, ordenar_por, segundos), indent=2, ensure_ascii=False
    )
    if salida is not None:
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text(texto + "\n", encoding="utf-8")
    sys.stdout.write(texto + "\n")


def _avisar_fuga(
    torneo_def: DefinicionTorneo, artefactos: ArtefactosModelo, dc: ParametrosCapa1
) -> None:
    fechas = [("Dixon-Coles", dc.fecha_referencia)]
    if artefactos.capa2 is not None:
        fechas.append(("Capa 2", artefactos.capa2.fecha_corte))
    for nombre, fecha in fechas:
        if fecha > torneo_def.fecha_inicio:
            typer.echo(
                f"Aviso: {nombre} se entreno con datos hasta {fecha.isoformat()}, despues del "
                f"inicio del torneo ({torneo_def.fecha_inicio.isoformat()}). No es una "
                "prediccion previa honesta.",
                err=True,
            )


def _avisar_sedes(torneo_def: DefinicionTorneo) -> None:
    equipos = {e.nombre for e in torneo_def.equipos}
    sedes = sorted({c.pais_sede for c in torneo_def.llave if c.pais_sede} - equipos)
    if sedes:
        typer.echo(
            "Aviso: estos paises sede no juegan el torneo, sus cruces son neutrales: "
            + ", ".join(sedes),
            err=True,
        )


def _avisar_desconocidos(torneo_def: DefinicionTorneo, dc: ParametrosCapa1) -> None:
    desconocidos = [e.nombre for e in torneo_def.equipos if not dc.conoce(e)]
    if desconocidos:
        typer.echo(
            "Aviso: sin historial en Dixon-Coles (parametros por defecto, baja confianza): "
            + ", ".join(desconocidos),
            err=True,
        )


def _como_dict(
    resultado: ResultadoTorneo, nivel: int, ordenar_por: str, segundos: float
) -> dict[str, object]:
    return {
        "torneo": resultado.torneo,
        "n_simulaciones": resultado.n_simulaciones,
        "seed": resultado.seed,
        "nivel": nivel,
        "segundos": round(segundos, 2),
        "ordenado_por": ordenar_por,
        "equipos": [
            {
                "equipo": f.equipo.nombre,
                "grupo": f.grupo,
                "p_posicion": [round(p, 4) for p in f.p_posicion],
                **{col: round(float(getattr(f, col)), 4) for col in COLUMNAS_RESUMEN},
            }
            for f in ordenar_resumen(resultado.equipos, ordenar_por)
        ],
        "finales_frecuentes": [
            {
                "equipo_a": fp.equipo_a.nombre,
                "equipo_b": fp.equipo_b.nombre,
                "probabilidad": round(fp.probabilidad, 4),
            }
            for fp in resultado.finales_frecuentes
        ],
    }
