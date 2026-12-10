"""Persistencia JSON de artefactos de Capa 0: ratings Elo + d calibrado.

RF-001/002, ADR-003 S6, ADR-006. Formato:

    {
      "d_calibrado": 0.2873 | null,   # null hasta correr `elo calibrar`
      "datos_hasta": "2026-06-11",    # primer dia NO usado (fecha de corte)
      "calibracion": {...} | null,    # metadata de ResultadoCalibracionD
      "ratings": {"Argentina": 2081.1, ...}
    }
"""

from datetime import date
from pathlib import Path

from horizonte_de_gol.domain.entities import (
    ConfiguracionCapa0,
    Equipo,
    ParametrosCapa0,
    ResultadoCalibracionD,
)
from horizonte_de_gol.infrastructure.persistence._json_atomico import (
    escribir_json_atomico,
    leer_json,
)
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError

COMANDO_CALCULAR = "horizonte-de-gol elo calcular"
COMANDO_CALIBRAR = "horizonte-de-gol elo calibrar --fecha-corte AAAA-MM-DD"


def guardar_ratings(
    path: Path, ratings: dict[Equipo, float], d_calibrado: float | None, *, datos_hasta: date
) -> None:
    """Persiste equipo->rating y d (None = todavia sin calibrar), de forma atomica.

    `datos_hasta` es el primer dia que los ratings NO vieron: permite detectar fuga de
    datos al predecir o simular algo anterior (RF-014).
    """
    escribir_json_atomico(
        path,
        {
            "d_calibrado": d_calibrado,
            "datos_hasta": datos_hasta.isoformat(),
            "calibracion": None,
            "ratings": {equipo.nombre: rating for equipo, rating in ratings.items()},
        },
    )


def cargar_ratings(path: Path) -> tuple[dict[Equipo, float], float | None]:
    """Lee equipo->rating y d_calibrado (None si no se calibro).

    Artefactos viejos guardaban 0.0 como placeholder: se lee como None.
    """
    data = leer_json(path)
    ratings = {Equipo(nombre): float(rating) for nombre, rating in data["ratings"].items()}
    d_raw = data.get("d_calibrado")
    d = float(d_raw) if d_raw else None
    return ratings, d


def guardar_calibracion(path: Path, resultado: ResultadoCalibracionD) -> None:
    """Actualiza solo d_calibrado y la metadata de calibracion, preservando el resto."""
    data = leer_json(path)
    data["d_calibrado"] = resultado.d_calibrado
    data["calibracion"] = resultado.como_dict()
    escribir_json_atomico(path, data)


def cargar_parametros_capa0(path: Path, config: ConfiguracionCapa0) -> ParametrosCapa0:
    """Carga el artefacto de Capa 0 listo para el predictor (ADR-006).

    Raises:
        ArtefactoNoDisponibleError: si no existe el archivo o d no esta calibrado.
    """
    if not path.exists():
        raise ArtefactoNoDisponibleError(
            f"No hay ratings Elo en {path}. Corré primero: {COMANDO_CALCULAR}"
        )
    try:
        ratings, d = cargar_ratings(path)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ArtefactoNoDisponibleError(
            f"{path} esta corrupto o tiene un formato inesperado ({e!r}). "
            f"Regeneralo con: {COMANDO_CALCULAR}"
        ) from e
    if d is None:
        raise ArtefactoNoDisponibleError(
            f"Los ratings de {path} no tienen d calibrado. Corré primero: {COMANDO_CALIBRAR}"
        )
    try:
        return ParametrosCapa0(
            ratings=ratings,
            d=d,
            ventaja_local=config.ventaja_local,
            rating_inicial=config.rating_inicial,
        )
    except ValueError as e:
        raise ArtefactoNoDisponibleError(
            f"{path} tiene valores invalidos ({e}). Regeneralo con: {COMANDO_CALCULAR} "
            f"y {COMANDO_CALIBRAR}"
        ) from e


def cargar_datos_hasta(path: Path) -> date | None:
    """Primer dia que los ratings no vieron; None si el artefacto es anterior a este campo."""
    try:
        valor = leer_json(path).get("datos_hasta")
    except (OSError, ValueError) as e:
        raise ArtefactoNoDisponibleError(f"No se pudo leer {path} ({e!r}).") from e
    return date.fromisoformat(valor) if valor else None
