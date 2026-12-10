"""Persistencia JSON de artefactos de Capa 0: ratings Elo + d calibrado.

RF-001/002, ADR-003 S6.
"""

import json
import tempfile
from pathlib import Path
from typing import Any

from horizonte_de_gol.domain.entities import Equipo

RATING_INICIAL_DEFAULT = 1500.0


def guardar_ratings(path: Path, ratings: dict[Equipo, float], d_calibrado: float) -> None:
    """Persiste equipo->rating y el parametro d calibrado (RF-002) como JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "d_calibrado": d_calibrado,
        "ratings": {equipo.nombre: rating for equipo, rating in ratings.items()},
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def cargar_ratings(path: Path) -> tuple[dict[Equipo, float], float]:
    """Lee equipo->rating y d_calibrado."""
    data = json.loads(path.read_text(encoding="utf-8"))
    ratings = {Equipo(nombre): rating for nombre, rating in data["ratings"].items()}
    return ratings, float(data["d_calibrado"])


def rating_de(ratings: dict[Equipo, float], equipo: Equipo) -> float:
    """RF-001: un equipo sin partidos devuelve el rating inicial (1500), sin error."""
    return ratings.get(equipo, RATING_INICIAL_DEFAULT)


def actualizar_d_calibrado(path: Path, d_calibrado: float) -> None:
    """Actualiza solo el campo d_calibrado del JSON, preservando el resto.

    Escritura atomica (tempfile + rename) para evitar corrupcion.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    data["d_calibrado"] = d_calibrado
    _escribir_json_atomico(path, data)


def _escribir_json_atomico(path: Path, data: dict[str, Any]) -> None:
    """Escribe JSON con escritura atomica."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
        suffix=".tmp",
    ) as tmp:
        json.dump(data, tmp, indent=2, ensure_ascii=False)
        tmp_path = Path(tmp.name)
    tmp_path.replace(path)
