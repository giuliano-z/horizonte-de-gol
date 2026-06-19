"""Comando `predecir` - RF-002/004/009 (prediccion de un partido)."""

import json
import sys
from pathlib import Path

import typer

from horizonte_de_gol.domain.entities import Equipo
from horizonte_de_gol.domain.layers.capa0_elo.predictor import (
    TipoSede,
    predecir,
)
from horizonte_de_gol.infrastructure.persistence.ratings_store import (
    cargar_ratings,
    rating_de,
)

app = typer.Typer(help="Predice W/D/L para un partido (RF-002/004/009).")


@app.command()
def elo(
    ratings: Path = typer.Option(
        ..., "--ratings", help="JSON con ratings Elo (output de 'elo calcular')."
    ),
    local: str = typer.Option(
        ..., "--local", help="Nombre del equipo local."
    ),
    visitante: str = typer.Option(
        ..., "--visitante", help="Nombre del equipo visitante."
    ),
    sede: str = typer.Option(
        "local-visitante", "--sede",
        help="Tipo de sede: 'local-visitante' o 'neutral'.",
    ),
) -> None:
    """Predice P(W)/P(D)/P(L) para un partido usando Elo + Davidson.

    Requiere ratings calibrados (ejecutar 'elo calibrar' primero).

    Ejemplo:

        horizonte-de-gol predecir elo --ratings data/processed/ratings.json --local "Argentina" --visitante "Brazil" --sede local-visitante
    """
    if not ratings.exists():
        typer.echo(f"Error: el archivo '{ratings}' no existe.", err=True)
        raise typer.Exit(code=1)

    if sede not in ("local-visitante", "neutral"):
        typer.echo(
            f"Error: sede debe ser 'local-visitante' o 'neutral', "
            f"recibido '{sede}'.",
            err=True,
        )
        raise typer.Exit(code=1)

    # Cargar ratings y d
    try:
        ratings_dict, d = cargar_ratings(ratings)
    except Exception as e:
        typer.echo(f"Error al leer '{ratings}': {e}", err=True)
        raise typer.Exit(code=1)

    # Verificar que d esta calibrado
    if d == 0.0:
        typer.echo(
            "Error: d no calibrado. Ejecutá: horizonte-de-gol elo calibrar "
            "--ratings <archivo> --dataset <csv> --fecha-corte YYYY-MM-DD",
            err=True,
        )
        raise typer.Exit(code=1)

    # Obtener ratings de los equipos
    equipo_local = Equipo(local)
    equipo_visitante = Equipo(visitante)

    r_local = rating_de(ratings_dict, equipo_local)
    r_visitante = rating_de(ratings_dict, equipo_visitante)

    # Predecir
    try:
        prediccion = predecir(r_local, r_visitante, sede, d)  # type: ignore[arg-type]
    except ValueError as e:
        typer.echo(f"Error en prediccion: {e}", err=True)
        raise typer.Exit(code=1)

    # Output JSON
    output = {
        "local": local,
        "visitante": visitante,
        "rating_local": round(r_local, 1),
        "rating_visitante": round(r_visitante, 1),
        "sede": sede,
        "d": round(d, 4),
        "p_local": round(prediccion.p_w, 3),
        "p_empate": round(prediccion.p_d, 3),
        "p_visitante": round(prediccion.p_l, 3),
    }
    json.dump(output, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
