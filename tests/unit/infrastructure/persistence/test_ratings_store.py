"""Tests unitarios de RatingsStoreJSON (RF-001)."""

import json
from datetime import date
from pathlib import Path

import pytest

from horizonte_de_gol.domain.entities import (
    ConfiguracionCapa0,
    Equipo,
    ParametrosCapa0,
    ResultadoCalibracionD,
)
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError
from horizonte_de_gol.infrastructure.persistence.ratings_store import (
    cargar_datos_hasta,
    cargar_parametros_capa0,
    cargar_ratings,
    guardar_calibracion,
    guardar_ratings,
)

_HASTA = date(2026, 6, 11)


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

        guardar_ratings(ruta, ratings_original, d_calibrado, datos_hasta=_HASTA)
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
    """rating_de vive en ParametrosCapa0 desde ADR-006 (RF-001)."""

    def test_rating_de_devuelve_inicial_si_no_existe(self) -> None:
        """Devuelve 1500.0 si el equipo no esta en el dict."""
        parametros = ParametrosCapa0(ratings={}, d=0.3, ventaja_local=100.0, rating_inicial=1500.0)
        assert parametros.rating_de(Equipo("Chile")) == 1500.0


class TestArtefactoCapa0:
    """ADR-006: el store traduce artefactos incompletos a errores explicitos."""

    def test_sin_archivo_pide_correr_elo_calcular(self, tmp_path: Path) -> None:
        with pytest.raises(ArtefactoNoDisponibleError, match="elo calcular"):
            cargar_parametros_capa0(tmp_path / "no.json", ConfiguracionCapa0())

    def test_sin_d_pide_correr_elo_calibrar(self, tmp_path: Path) -> None:
        ruta = tmp_path / "ratings.json"
        guardar_ratings(ruta, {Equipo("A"): 1600.0}, d_calibrado=None, datos_hasta=_HASTA)
        with pytest.raises(ArtefactoNoDisponibleError, match="elo calibrar"):
            cargar_parametros_capa0(ruta, ConfiguracionCapa0())

    def test_placeholder_viejo_cero_se_lee_como_sin_calibrar(self, tmp_path: Path) -> None:
        ruta = tmp_path / "ratings.json"
        ruta.write_text('{"d_calibrado": 0.0, "ratings": {"A": 1600.0}}', encoding="utf-8")
        _, d = cargar_ratings(ruta)
        assert d is None

    def test_calibracion_preserva_ratings_y_guarda_metadata(self, tmp_path: Path) -> None:
        ruta = tmp_path / "ratings.json"
        guardar_ratings(
            ruta, {Equipo("A"): 1600.0, Equipo("B"): 1400.0}, d_calibrado=None, datos_hasta=_HASTA
        )
        resultado = ResultadoCalibracionD(
            d_calibrado=0.29,
            log_loss_final=0.94,
            n_partidos_training=100,
            n_partidos_clampeados=2,
            porcentaje_clampeados=2.0,
            iteraciones=20,
            fecha_corte=date(2022, 1, 1),
        )
        guardar_calibracion(ruta, resultado)

        parametros = cargar_parametros_capa0(ruta, ConfiguracionCapa0(ventaja_local=80.0))
        assert parametros.d == 0.29
        assert parametros.ventaja_local == 80.0
        assert parametros.rating_de(Equipo("B")) == 1400.0
        data = json.loads(ruta.read_text(encoding="utf-8"))
        assert data["calibracion"]["fecha_corte"] == "2022-01-01"

    @pytest.mark.parametrize("contenido", ["{no es json", "[]", '{"d_calibrado": 0.3}'])
    def test_artefacto_corrupto_falla_con_mensaje(self, tmp_path: Path, contenido: str) -> None:
        ruta = tmp_path / "ratings.json"
        ruta.write_text(contenido, encoding="utf-8")
        with pytest.raises(ArtefactoNoDisponibleError, match="corrupto"):
            cargar_parametros_capa0(ruta, ConfiguracionCapa0())


class TestDatosHasta:
    """La fecha de corte de los ratings viaja en el artefacto (RF-014: aviso de fuga)."""

    def test_round_trip_y_sobrevive_a_la_calibracion(self, tmp_path: Path) -> None:
        ruta = tmp_path / "ratings.json"
        guardar_ratings(ruta, {Equipo("A"): 1600.0}, d_calibrado=None, datos_hasta=_HASTA)
        assert cargar_datos_hasta(ruta) == _HASTA

    def test_artefacto_viejo_sin_fecha_devuelve_none(self, tmp_path: Path) -> None:
        ruta = tmp_path / "ratings.json"
        ruta.write_text('{"d_calibrado": 0.3, "ratings": {"A": 1600.0}}', encoding="utf-8")
        assert cargar_datos_hasta(ruta) is None

    def test_archivo_ilegible_falla_explicito(self, tmp_path: Path) -> None:
        with pytest.raises(ArtefactoNoDisponibleError, match="No se pudo leer"):
            cargar_datos_hasta(tmp_path / "no.json")
