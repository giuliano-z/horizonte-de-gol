"""Persistencia JSON de artefactos de Capa 1: parametros Dixon-Coles.

RF-003/004, ADR-003 S6, ADR-006, ADR-007. Formato:

    {
      "fecha_referencia": "2026-06-11",
      "intercepto": 0.097, "gamma": 0.24, "rho": -0.07,
      "por_defecto": {"alpha": ..., "beta": ..., "baja_confianza": true, "n_partidos": 0},
      "diagnostico": {...},
      "equipos": {"Argentina": {"alpha": 1.06, "beta": 1.46, "baja_confianza": false,
                                "n_partidos": 77}, ...}
    }
"""

from datetime import date
from pathlib import Path
from typing import Any

from horizonte_de_gol.domain.entities import (
    DiagnosticoDixonColes,
    Equipo,
    ParametrosCapa1,
    ParametrosEquipoDC,
)
from horizonte_de_gol.infrastructure.persistence._json_atomico import (
    escribir_json_atomico,
    leer_json,
)
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError

COMANDO_ESTIMAR = "horizonte-de-gol dixon-coles estimar --fecha-corte AAAA-MM-DD"


def _equipo_a_dict(p: ParametrosEquipoDC) -> dict[str, Any]:
    return {
        "alpha": p.alpha,
        "beta": p.beta,
        "baja_confianza": p.baja_confianza,
        "n_partidos": p.n_partidos,
    }


def _equipo_de_dict(d: dict[str, Any]) -> ParametrosEquipoDC:
    baja_confianza = d["baja_confianza"]
    if not isinstance(baja_confianza, bool):
        raise ValueError(f"baja_confianza debe ser booleano, recibido {baja_confianza!r}")
    return ParametrosEquipoDC(
        alpha=float(d["alpha"]),
        beta=float(d["beta"]),
        baja_confianza=baja_confianza,
        n_partidos=int(d["n_partidos"]),
    )


def guardar_parametros_capa1(
    path: Path, parametros: ParametrosCapa1, diagnostico: DiagnosticoDixonColes
) -> None:
    """Persiste los parametros Dixon-Coles de forma atomica."""
    escribir_json_atomico(
        path,
        {
            "fecha_referencia": parametros.fecha_referencia.isoformat(),
            "intercepto": parametros.intercepto,
            "gamma": parametros.gamma,
            "rho": parametros.rho,
            "por_defecto": _equipo_a_dict(parametros.por_defecto),
            "diagnostico": diagnostico.como_dict(),
            "equipos": {
                equipo.nombre: _equipo_a_dict(p)
                for equipo, p in sorted(parametros.equipos.items(), key=lambda kv: kv[0].nombre)
            },
        },
    )


def cargar_parametros_capa1(path: Path) -> ParametrosCapa1:
    """Carga el artefacto de Capa 1 listo para el predictor (ADR-006).

    Raises:
        ArtefactoNoDisponibleError: si no existe el archivo o esta corrupto.
    """
    if not path.exists():
        raise ArtefactoNoDisponibleError(
            f"No hay parametros Dixon-Coles en {path}. Corré primero: {COMANDO_ESTIMAR}"
        )
    try:
        data = leer_json(path)
        return ParametrosCapa1(
            equipos={
                Equipo(nombre): _equipo_de_dict(valores)
                for nombre, valores in data["equipos"].items()
            },
            intercepto=float(data["intercepto"]),
            gamma=float(data["gamma"]),
            rho=float(data["rho"]),
            por_defecto=_equipo_de_dict(data["por_defecto"]),
            fecha_referencia=date.fromisoformat(data["fecha_referencia"]),
        )
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ArtefactoNoDisponibleError(
            f"{path} esta corrupto o tiene un formato inesperado ({e!r}). "
            f"Regeneralo con: {COMANDO_ESTIMAR}"
        ) from e
