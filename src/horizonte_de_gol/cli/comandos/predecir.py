"""Comando `predecir` - RF-002/004/009 (prediccion de un partido)."""

import json
import sys
from datetime import date
from pathlib import Path

import typer

from horizonte_de_gol.cli._comun import RUTA_CONFIG, RUTA_RATINGS, salir_con_error
from horizonte_de_gol.domain.entities import ContextoPrediccion, Equipo, Partido, TipoSede
from horizonte_de_gol.domain.layers.capa0_elo.predictor import Capa0Predictor
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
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
