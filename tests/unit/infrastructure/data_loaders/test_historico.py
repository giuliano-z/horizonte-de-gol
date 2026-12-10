"""Tests unitarios del cargador de historico (RF-001)."""

from pathlib import Path

import pytest

from horizonte_de_gol.infrastructure.data_loaders.historico import (
    cargar_historico,
    cargar_partidos_jugados,
)

# ── helpers ──────────────────────────────────────────────────────────


def _crear_csv(tmp_path: Path, filename: str, lines: list[str]) -> Path:
    """Escribe un CSV con header + lineas y devuelve la ruta."""
    path = tmp_path / filename
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


CSV_HEADER = "date,home_team,away_team,home_score,away_score,tournament,city,country,neutral"


# ── tests ────────────────────────────────────────────────────────────


class TestCargadorHistorico:
    """Tests para cargar_historico() (RF-001)."""

    def test_carga_csv_valido(self, tmp_path: Path) -> None:
        """Carga un CSV con 3 partidos y verifica columnas y cantidad."""
        csv_path = _crear_csv(
            tmp_path,
            "valido.csv",
            [
                CSV_HEADER,
                "2020-01-01,Argentina,Brasil,2,1,Friendly,Buenos Aires,Argentina,FALSE",
                "2020-06-15,Francia,Italia,0,0,Friendly,Paris,France,TRUE",
                "2020-12-20,Chile,Peru,3,2,Copa America,Santiago,Chile,FALSE",
            ],
        )
        df = cargar_historico(csv_path)

        assert len(df) == 3
        assert list(df.columns) == [
            "fecha",
            "equipo_local",
            "equipo_visitante",
            "goles_local",
            "goles_visitante",
            "tipo_sede",
        ]
        assert df["fecha"].dtype == "object"  # datetime.date
        assert df["tipo_sede"].iloc[0] == "local"
        assert df["tipo_sede"].iloc[1] == "neutral"
        assert df["tipo_sede"].iloc[2] == "local"

    def test_orden_cronologico(self, tmp_path: Path) -> None:
        """Los partidos se devuelven ordenados por fecha ascendente."""
        csv_path = _crear_csv(
            tmp_path,
            "desordenado.csv",
            [
                CSV_HEADER,
                "2022-03-01,EquipoA,EquipoB,1,0,Friendly,CityA,CountryA,FALSE",
                "2021-01-01,EquipoC,EquipoD,2,2,Friendly,CityC,CountryC,FALSE",
                "2023-07-15,EquipoE,EquipoF,0,1,Friendly,CityE,CountryE,FALSE",
            ],
        )
        df = cargar_historico(csv_path)

        fechas = df["fecha"].tolist()
        assert fechas == sorted(fechas), "Debe estar ordenado cronologicamente"

    def test_columnas_faltantes_lanza_error(self, tmp_path: Path) -> None:
        """Si falta una columna requerida, lanza ValueError con mensaje claro."""
        csv_path = _crear_csv(
            tmp_path,
            "faltante.csv",
            [
                "date,home_team,away_team,home_score,away_score",
                "2020-01-01,Arg,Bra,2,1",
            ],
        )
        with pytest.raises(ValueError, match="Columnas faltantes"):
            cargar_historico(csv_path)

    def test_carga_csv_con_partidos_futuros_si_se_permite_explicitamente(
        self, tmp_path: Path
    ) -> None:
        """incluir_sin_resultado=True acepta scores nulos; False los rechaza."""
        csv_path = _crear_csv(
            tmp_path,
            "futuros.csv",
            [
                CSV_HEADER,
                "2020-01-01,Argentina,Brasil,2,1,Friendly,BA,Argentina,FALSE",
                "2026-06-16,Francia,Italia,,,WorldCup,Paris,France,TRUE",
                "2020-06-15,Chile,Peru,3,2,CopaAmerica,Santiago,Chile,FALSE",
            ],
        )

        # Default (False) debe rechazar por nulos en home_score/away_score
        with pytest.raises(ValueError, match="Valores nulos"):
            cargar_historico(csv_path)

        # Con True debe aceptar y mantener la fila futura con NaN
        df = cargar_historico(csv_path, incluir_sin_resultado=True)
        assert len(df) == 3, f"Esperadas 3 filas, obtenidas {len(df)}"
        assert df["goles_local"].isna().sum() == 1, "La fila futura debe tener NaN en goles_local"
        assert df["goles_visitante"].isna().sum() == 1, (
            "La fila futura debe tener NaN en goles_visitante"
        )


class TestCargarPartidosJugados:
    """cargar_partidos_jugados descarta fixtures futuros y rechaza huecos (RNF-009)."""

    def test_descarta_futuros_y_castea_goles(self, tmp_path: Path) -> None:
        csv_path = _crear_csv(
            tmp_path,
            "futuros.csv",
            [
                CSV_HEADER,
                "2020-01-01,Argentina,Brasil,2,1,Friendly,BA,Argentina,FALSE",
                "2020-06-15,Chile,Peru,3,2,CopaAmerica,Santiago,Chile,FALSE",
                "2026-06-16,Francia,Italia,,,WorldCup,Paris,France,TRUE",
            ],
        )
        df = cargar_partidos_jugados(csv_path)
        assert len(df) == 2
        assert df["goles_local"].tolist() == [2, 3]
        assert str(df["goles_local"].dtype).startswith("int")

    def test_partido_sin_resultado_en_el_pasado_falla(self, tmp_path: Path) -> None:
        csv_path = _crear_csv(
            tmp_path,
            "hueco.csv",
            [
                CSV_HEADER,
                "2020-01-01,Argentina,Brasil,2,1,Friendly,BA,Argentina,FALSE",
                "2020-03-01,Uruguay,Paraguay,,,Friendly,Montevideo,Uruguay,FALSE",
                "2020-06-15,Chile,Peru,3,2,CopaAmerica,Santiago,Chile,FALSE",
            ],
        )
        with pytest.raises(ValueError, match="Uruguay vs Paraguay"):
            cargar_partidos_jugados(csv_path)
