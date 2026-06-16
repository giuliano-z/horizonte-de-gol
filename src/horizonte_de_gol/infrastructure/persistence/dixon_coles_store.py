"""Persistencia JSON de artefactos de Capa 1: alpha/beta por equipo + rho/gamma.

RF-003/004, ADR-003 S6.
"""

import json
from pathlib import Path

from horizonte_de_gol.domain.entities import Equipo


def guardar_parametros(
    path: Path,
    parametros: dict[Equipo, tuple[float, float, bool]],
    rho: float,
    gamma: float,
) -> None:
    """Persiste equipo->(alpha, beta, baja_confianza) + rho/gamma globales como JSON."""
    data = {
        "rho": rho,
        "gamma": gamma,
        "equipos": {
            equipo.nombre: {"alpha": a, "beta": b, "baja_confianza": bc}
            for equipo, (a, b, bc) in parametros.items()
        },
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def cargar_parametros(
    path: Path,
) -> tuple[dict[Equipo, tuple[float, float, bool]], float, float]:
    """Lee equipo->(alpha, beta, baja_confianza) + rho/gamma globales."""
    data = json.loads(path.read_text(encoding="utf-8"))
    parametros = {
        Equipo(nombre): (v["alpha"], v["beta"], v["baja_confianza"])
        for nombre, v in data["equipos"].items()
    }
    return parametros, float(data["rho"]), float(data["gamma"])
