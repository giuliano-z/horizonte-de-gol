"""Comando `pipeline` - RF-013 (pipeline completo para un torneo)."""

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import typer

from horizonte_de_gol.aplicacion.modelo import historial_antes_de
from horizonte_de_gol.aplicacion.presentacion import prediccion_como_dict, resumen_como_dict
from horizonte_de_gol.cli._comun import (
    RUTA_CAPA2,
    RUTA_CONFIG,
    RUTA_DATASET,
    RUTA_DIXON_COLES,
    RUTA_RATINGS,
    salir_con_error,
)
from horizonte_de_gol.cli.comandos.simular import preparar_torneo, simular_nivel
from horizonte_de_gol.domain.entities import COLUMNAS_RESUMEN
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados

app = typer.Typer(help="Ejecuta el pipeline completo (Capas 0-3) para un torneo (RF-013).")


@app.command()
def correr(
    definicion: Path = typer.Argument(..., help="YAML con la definicion del torneo."),
    nivel: int = typer.Option(2, "--nivel", min=0, max=2, help="Capa del pipeline: 0, 1 o 2."),
    n: int | None = typer.Option(None, "--n", min=1, help="Simulaciones (default: config)."),
    seed: int | None = typer.Option(None, "--seed", help="Semilla (default: config)."),
    ordenar_por: str = typer.Option(
        "p_campeon", "--ordenar-por", help=f"Columna: {', '.join(COLUMNAS_RESUMEN)}."
    ),
    salida: Path | None = typer.Option(None, "--salida", help="Guardar tambien el JSON."),
    dataset: Path = typer.Option(RUTA_DATASET, help="Historico (forma, H2H y descanso)."),
    ratings: Path = typer.Option(RUTA_RATINGS, help="Artefacto de Capa 0."),
    parametros_dc: Path = typer.Option(
        RUTA_DIXON_COLES, "--dixon-coles", help="Artefacto de Capa 1 (siempre necesario)."
    ),
    coeficientes: Path = typer.Option(RUTA_CAPA2, "--capa2", help="Artefacto de Capa 2."),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Para cada partido de grupo: P(G)/P(E)/P(P), goles esperados, marcador mas probable
    y desglose de factores; al final, el resumen Monte Carlo del torneo (RF-012).

    Todo se calcula con lo que se sabia al inicio del torneo. Si falta un paso
    previo (ratings, Dixon-Coles, coeficientes), dice cual correr.

    Ejemplo:

        horizonte-de-gol pipeline correr data/torneos/mundial_2026.yaml --n 100000
    """
    if ordenar_por not in COLUMNAS_RESUMEN:
        salir_con_error(f"--ordenar-por debe ser una de: {', '.join(COLUMNAS_RESUMEN)}.")
    inicio = time.perf_counter()
    torneo_def, modelo, avisos = preparar_torneo(
        definicion, [nivel], dataset, ratings, parametros_dc, coeficientes, config
    )
    historial = historial_antes_de(
        cargar_partidos_jugados(dataset), torneo_def.fecha_inicio, modelo
    )
    predictor = modelo.predictores[nivel]
    partidos = []
    for partido in torneo_def.partidos_grupo:
        # Mismo criterio que el Monte Carlo: la foto es la del inicio del torneo.
        contexto = historial.contexto(replace(partido, fecha=torneo_def.fecha_inicio))
        partidos.append(
            {
                "fecha": partido.fecha.isoformat(),
                "grupo": torneo_def.grupo_de(partido.equipo_local),
                "local": partido.equipo_local.nombre,
                "visitante": partido.equipo_visitante.nombre,
                "sede": partido.tipo_sede.value,
                **prediccion_como_dict(predictor, contexto, modelo.dixon_coles),
            }
        )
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
        "avisos": avisos,
        "partidos": partidos,
        "resumen": resumen_como_dict(resultado, ordenar_por),
        "segundos": round(time.perf_counter() - inicio, 2),
    }
    texto = json.dumps(salida_dict, indent=2, ensure_ascii=False)
    if salida is not None:
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text(texto + "\n", encoding="utf-8")
    sys.stdout.write(texto + "\n")
