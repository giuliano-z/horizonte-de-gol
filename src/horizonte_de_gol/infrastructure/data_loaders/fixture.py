"""Carga de la definicion de torneo/fixture (JSON/YAML). RF-010/011, SRS S6.

TODO (F3): el formato exacto del fixture (grupos, bracket, criterios de
clasificacion) todavia no esta definido - placeholder deliberado (Axioma 3).
"""

from pathlib import Path
from typing import Any


def cargar_fixture(path: Path) -> dict[str, Any]:
    """TODO: parsear y validar la definicion de torneo configurable (SRS S6)."""
    raise NotImplementedError
