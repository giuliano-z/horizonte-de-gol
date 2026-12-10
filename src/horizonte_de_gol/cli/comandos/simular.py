"""Comando `simular` - RF-010/011/012 (Monte Carlo de torneo), ADR-009."""

import json
import sys
import time
from pathlib import Path

import typer

from horizonte_de_gol.cli._comun import (
    RUTA_CAPA2,
    RUTA_CONFIG,
    RUTA_DATASET,
    RUTA_DIXON_COLES,
    RUTA_RATINGS,
    exigir_archivo,
    salir_con_error,
)
from horizonte_de_gol.cli._modelo import (
    ModeloCargado,
    avisos_de_fuga,
    cargar_modelo,
    historial_antes_de,
)
from horizonte_de_gol.cli._presentacion import resumen_como_dict
from horizonte_de_gol.domain.entities import (
    COLUMNAS_RESUMEN,
    DefinicionTorneo,
    ResultadoTorneo,
)
from horizonte_de_gol.domain.layers.capa3_montecarlo.simulador import SimuladorTorneo
from horizonte_de_gol.infrastructure.data_loaders.fixture import (
    TorneoInvalidoError,
    cargar_torneo,
)
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError

app = typer.Typer(help="Corre la simulacion Monte Carlo de un torneo (RF-010/011/012).")


def preparar_torneo(
    definicion: Path,
    niveles: list[int],
    dataset: Path,
    ratings: Path,
    dixon_coles: Path,
    capa2: Path,
    config: Path,
) -> tuple[DefinicionTorneo, ModeloCargado, list[str]]:
    """Carga torneo y modelo, y avisa fuga, equipos sin historial y sedes que no juegan.

    Termina con codigo 1 si falta algo (nunca falla en silencio).
    """
    exigir_archivo(dataset, "el dataset")
    try:
        torneo_def = cargar_torneo(definicion)
    except TorneoInvalidoError as e:
        salir_con_error(str(e))
    try:
        modelo = cargar_modelo(niveles, config, ratings, dixon_coles, capa2)
    except (ArtefactoNoDisponibleError, ValueError) as e:
        salir_con_error(str(e))
    avisos = avisos_de_fuga(modelo, torneo_def.fecha_inicio)
    desconocidos = [e.nombre for e in torneo_def.equipos if not modelo.dixon_coles.conoce(e)]
    if desconocidos:
        typer.echo(
            "Aviso: sin historial en Dixon-Coles (parametros por defecto, baja confianza): "
            + ", ".join(desconocidos),
            err=True,
        )
    nombres = {e.nombre for e in torneo_def.equipos}
    sedes = sorted({c.pais_sede for c in torneo_def.llave if c.pais_sede} - nombres)
    if sedes:
        typer.echo(
            "Aviso: estos paises sede no juegan el torneo, sus cruces son neutrales: "
            + ", ".join(sedes),
            err=True,
        )
    return torneo_def, modelo, avisos


def simular_nivel(
    torneo_def: DefinicionTorneo,
    modelo: ModeloCargado,
    nivel: int,
    dataset: Path,
    n: int,
    seed: int,
) -> ResultadoTorneo:
    """Monte Carlo con el historial cortado en el inicio del torneo (ADR-009)."""
    historial = historial_antes_de(
        cargar_partidos_jugados(dataset), torneo_def.fecha_inicio, modelo
    )
    try:
        simulador = SimuladorTorneo(
            torneo_def, modelo.predictores[nivel], modelo.dixon_coles, historial.contexto
        )
        return simulador.simular(n, seed)
    except ValueError as e:
        salir_con_error(str(e))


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
    torneo_def, modelo, _ = preparar_torneo(
        definicion, [nivel], dataset, ratings, parametros_dc, coeficientes, config
    )
    inicio = time.perf_counter()
    resultado = simular_nivel(
        torneo_def,
        modelo,
        nivel,
        dataset,
        n if n is not None else modelo.config.n_simulaciones,
        seed if seed is not None else modelo.config.seed,
    )
    salida_dict = {
        "nivel": nivel,
        "segundos": round(time.perf_counter() - inicio, 2),
        **resumen_como_dict(resultado, ordenar_por),
    }
    texto = json.dumps(salida_dict, indent=2, ensure_ascii=False)
    if salida is not None:
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text(texto + "\n", encoding="utf-8")
    sys.stdout.write(texto + "\n")
