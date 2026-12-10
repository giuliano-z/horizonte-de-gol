"""Tests unitarios de RatingsStoreJSON (RF-001)."""

from pathlib import Path

import pytest

from horizonte_de_gol.domain.entities import Equipo
from horizonte_de_gol.infrastructure.persistence.ratings_store import (
    cargar_ratings,
    guardar_ratings,
    rating_de,
)


class TestRatingsStore:
    """Tests para guardar/cargar ratings (RF-001)."""

    def test_round_trip_preserva_ratings(self, tmp_path: Path) -> None:
        """Guardar dict con 3 equipos y cargarlo devuelve los mismos valores."""
        ruta = tmp_path / "sub" / "ratings.json"
        ratings_original = {
            Equipo("Brasil"): 1934.21,
            Equipo("Argentina"): 1921.73,
            Equipo("Uruguay"): 1850.0,
        }
        d_calibrado = 0.5

        guardar_ratings(ruta, ratings_original, d_calibrado)
        ratings_cargadas, d_cargado = cargar_ratings(ruta)

        assert d_cargado == d_calibrado
        for eq, rating in ratings_original.items():
            assert ratings_cargadas[eq] == rating
        assert len(ratings_cargadas) == len(ratings_original)

    def test_carga_archivo_inexistente_lanza_error_claro(self, tmp_path: Path) -> None:
        """Cargar un archivo que no existe lanza FileNotFoundError."""
        ruta = tmp_path / "no_existe.json"
        with pytest.raises(FileNotFoundError, match=str(ruta)):
            cargar_ratings(ruta)


class TestRatingDe:
    """Tests para rating_de() (RF-001)."""

    def test_rating_de_devuelve_inicial_si_no_existe(self) -> None:
        """Devuelve 1500.0 si el equipo no esta en el dict."""
        ratings: dict[Equipo, float] = {}
        assert rating_de(ratings, Equipo("Chile")) == 1500.0
