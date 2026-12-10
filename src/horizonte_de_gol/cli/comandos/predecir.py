"""Comando `predecir` - RF-002/004/009 (prediccion de un partido)."""

import json
import sys
from dataclasses import replace
from datetime import date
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
    parsear_fecha,
    salir_con_error,
)
from horizonte_de_gol.domain.entities import ContextoPrediccion, Equipo, Partido, TipoSede
from horizonte_de_gol.domain.layers.capa0_elo.predictor import Capa0Predictor
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import (
    Capa1Predictor,
    goles_esperados,
)
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos
from horizonte_de_gol.domain.layers.capa2_factores.integrador import IntegradorCapa2
from horizonte_de_gol.domain.pipeline.builder import PipelineBuilder
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.infrastructure.persistence.dixon_coles_store import cargar_parametros_capa1
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError
from horizonte_de_gol.infrastructure.persistence.ratings_store import cargar_parametros_capa0

app = typer.Typer(help="Predice G/E/P para un partido (RF-002/004/009).")

_SEDES = {"local": TipoSede.LOCAL, "neutral": TipoSede.NEUTRAL}


@app.command()
def elo(
    local: str = typer.Option(..., "--local", help="Equipo listado primero (local si sede=local)."),
    visitante: str = typer.Option(..., "--visitante", help="Equipo listado segundo."),
    sede: str = typer.Option("local", "--sede", help="'local' o 'neutral'."),
    ratings: Path = typer.Option(
        RUTA_RATINGS, "--ratings", help="JSON con ratings Elo y d calibrado."
    ),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Predice P(G)/P(E)/P(P) para un partido usando Elo + Davidson (Capa 0).

    Requiere ratings con d calibrado ('elo calcular' y luego 'elo calibrar').

    Ejemplo:

        horizonte-de-gol predecir elo --local Argentina --visitante Brazil --sede neutral
    """
    if sede not in _SEDES:
        salir_con_error(f"--sede debe ser 'local' o 'neutral', recibido '{sede}'.")
    cfg = cargar_configuracion(config).capa0
    try:
        parametros = cargar_parametros_capa0(ratings, cfg)
    except ArtefactoNoDisponibleError as e:
        salir_con_error(str(e))

    equipo_local, equipo_visitante = Equipo(local), Equipo(visitante)
    for equipo in (equipo_local, equipo_visitante):
        if not parametros.conoce(equipo):
            typer.echo(
                f"Aviso: '{equipo.nombre}' no tiene partidos en el historico; "
                f"se usa el rating inicial ({parametros.rating_inicial:.0f}).",
                err=True,
            )

    partido = Partido(equipo_local, equipo_visitante, date.today(), _SEDES[sede])
    prediccion = Capa0Predictor(parametros).predecir(ContextoPrediccion(partido=partido))

    salida = {
        "local": local,
        "visitante": visitante,
        "sede": sede,
        "rating_local": round(parametros.rating_de(equipo_local), 1),
        "rating_visitante": round(parametros.rating_de(equipo_visitante), 1),
        "d": round(parametros.d, 4),
        "p_local": round(prediccion.p_w, 3),
        "p_empate": round(prediccion.p_d, 3),
        "p_visitante": round(prediccion.p_l, 3),
    }
    json.dump(salida, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


@app.command()
def dc(
    local: str = typer.Option(..., "--local", help="Equipo listado primero (local si sede=local)."),
    visitante: str = typer.Option(..., "--visitante", help="Equipo listado segundo."),
    sede: str = typer.Option("local", "--sede", help="'local' o 'neutral'."),
    parametros_path: Path = typer.Option(
        RUTA_DIXON_COLES, "--parametros", help="JSON con los parametros Dixon-Coles."
    ),
) -> None:
    """Predice el marcador y P(G)/P(E)/P(P) con Dixon-Coles (Capa 1, RF-004).

    Requiere los parametros de 'dixon-coles estimar'. Devuelve la matriz de
    marcadores 0..8, el marcador mas probable y la marca de baja confianza.

    Ejemplo:

        horizonte-de-gol predecir dc --local Argentina --visitante Brazil --sede neutral
    """
    if sede not in _SEDES:
        salir_con_error(f"--sede debe ser 'local' o 'neutral', recibido '{sede}'.")
    try:
        parametros = cargar_parametros_capa1(parametros_path)
    except ArtefactoNoDisponibleError as e:
        salir_con_error(str(e))

    equipo_local, equipo_visitante = Equipo(local), Equipo(visitante)
    for equipo in (equipo_local, equipo_visitante):
        if not parametros.conoce(equipo):
            typer.echo(
                f"Aviso: '{equipo.nombre}' no tiene partidos en el historico; se usan "
                "los parametros por defecto (baja confianza).",
                err=True,
            )

    contexto = ContextoPrediccion(
        partido=Partido(equipo_local, equipo_visitante, date.today(), _SEDES[sede])
    )
    predictor = Capa1Predictor(parametros)
    matriz = predictor.matriz_goles(contexto)
    prediccion = predictor.predecir(contexto)
    lam, mu = goles_esperados(parametros, contexto)

    salida = {
        "local": local,
        "visitante": visitante,
        "sede": sede,
        "goles_esperados_local": round(lam, 3),
        "goles_esperados_visitante": round(mu, 3),
        "marcador_mas_probable": list(matriz.marcador_mas_probable),
        "baja_confianza": matriz.baja_confianza,
        "p_local": round(prediccion.p_w, 3),
        "p_empate": round(prediccion.p_d, 3),
        "p_visitante": round(prediccion.p_l, 3),
        "matriz": [[round(float(p), 4) for p in fila] for fila in matriz.matriz],
    }
    json.dump(salida, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


@app.command()
def completo(
    local: str = typer.Option(..., "--local", help="Equipo listado primero (local si sede=local)."),
    visitante: str = typer.Option(..., "--visitante", help="Equipo listado segundo."),
    sede: str = typer.Option("local", "--sede", help="'local' o 'neutral'."),
    fecha: str | None = typer.Option(
        None, "--fecha", help="Fecha del partido (AAAA-MM-DD). Por defecto, hoy."
    ),
    nivel: int = typer.Option(2, "--nivel", min=0, max=2, help="Capa maxima: 0, 1 o 2."),
    dataset: Path = typer.Option(RUTA_DATASET, help="Historico para forma, H2H y descanso."),
    ratings: Path = typer.Option(RUTA_RATINGS, help="Artefacto de Capa 0."),
    parametros_dc: Path = typer.Option(
        RUTA_DIXON_COLES, "--dixon-coles", help="Artefacto de Capa 1."
    ),
    coeficientes: Path = typer.Option(RUTA_CAPA2, "--capa2", help="Artefacto de Capa 2."),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Predice con el pipeline hasta NIVEL y muestra el desglose de cada factor (RF-009).

    Nivel 2 = Dixon-Coles + forma, H2H y descanso. Los factores miran solo
    partidos anteriores a FECHA.

    Ejemplo:

        horizonte-de-gol predecir completo --local Spain --visitante Argentina \\
            --sede neutral --fecha 2026-07-19
    """
    if sede not in _SEDES:
        salir_con_error(f"--sede debe ser 'local' o 'neutral', recibido '{sede}'.")
    dia = parsear_fecha(fecha, "--fecha") if fecha is not None else date.today()
    exigir_archivo(dataset, "el dataset")
    base_cfg = cargar_configuracion(config)
    cfg = replace(base_cfg, nivel_maximo_capa=nivel)
    try:
        artefactos = cargar_artefactos(cfg, ratings, parametros_dc, coeficientes)
        predictor = PipelineBuilder(cfg, artefactos).construir()
    except (ArtefactoNoDisponibleError, ValueError) as e:
        salir_con_error(str(e))

    historial = HistorialPartidos(cargar_partidos_jugados(dataset), cfg.capa2)
    partido = Partido(Equipo(local), Equipo(visitante), dia, _SEDES[sede])
    contexto = historial.contexto(partido)
    prediccion = predictor.predecir(contexto)

    salida: dict[str, object] = {
        "local": local,
        "visitante": visitante,
        "sede": sede,
        "fecha": dia.isoformat(),
        "nivel": nivel,
        "p_local": round(prediccion.p_w, 3),
        "p_empate": round(prediccion.p_d, 3),
        "p_visitante": round(prediccion.p_l, 3),
    }
    if isinstance(predictor, IntegradorCapa2):
        base = predictor.p_base.predecir(contexto)
        salida["base"] = {
            "p_local": round(base.p_w, 3),
            "p_empate": round(base.p_d, 3),
            "p_visitante": round(base.p_l, 3),
        }
        salida["desglose"] = {
            nombre: {
                "aplicado": c.delta.aplicado,
                "delta_w": round(c.delta.delta_w, 4),
                "delta_l": round(c.delta.delta_l, 4),
                "cambio_p_local": round(c.cambio_p_w, 4),
                "cambio_p_empate": round(c.cambio_p_d, 4),
                "cambio_p_visitante": round(c.cambio_p_l, 4),
            }
            for nombre, c in prediccion.desglose.items()
        }
    json.dump(salida, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
