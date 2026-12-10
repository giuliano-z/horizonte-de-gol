"""Persistencia JSON de los coeficientes calibrados de Capa 2. RF-005/006/007, ADR-008.

Formato:

    {"fecha_corte": "2026-06-11", "coeficientes": {"h2h": 0.33, ...}, "diagnostico": {...}}
"""

from datetime import date
from pathlib import Path

from horizonte_de_gol.domain.entities import DiagnosticoCapa2, ParametrosCapa2
from horizonte_de_gol.infrastructure.persistence._json_atomico import (
    escribir_json_atomico,
    leer_json,
)
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError

COMANDO_CALIBRAR = "horizonte-de-gol capa2 calibrar --fecha-corte AAAA-MM-DD"


def guardar_parametros_capa2(
    path: Path, parametros: ParametrosCapa2, diagnostico: DiagnosticoCapa2
) -> None:
    escribir_json_atomico(
        path,
        {
            "fecha_corte": parametros.fecha_corte.isoformat(),
            "coeficientes": dict(sorted(parametros.coeficientes.items())),
            "diagnostico": diagnostico.como_dict(),
        },
    )


def cargar_parametros_capa2(path: Path) -> ParametrosCapa2:
    """Raises ArtefactoNoDisponibleError si falta o esta corrupto, con el comando a correr."""
    if not path.exists():
        raise ArtefactoNoDisponibleError(
            f"No hay coeficientes de Capa 2 en {path}. Corré primero: {COMANDO_CALIBRAR}"
        )
    try:
        data = leer_json(path)
        coeficientes = data["coeficientes"]
        if not isinstance(coeficientes, dict):
            raise ValueError("coeficientes debe ser un objeto")
        return ParametrosCapa2(
            coeficientes={str(k): float(v) for k, v in coeficientes.items()},
            fecha_corte=date.fromisoformat(data["fecha_corte"]),
        )
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ArtefactoNoDisponibleError(
            f"{path} esta corrupto o tiene un formato inesperado ({e!r}). "
            f"Regeneralo con: {COMANDO_CALIBRAR}"
        ) from e
