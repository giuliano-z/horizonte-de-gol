"""Importacion de resultados de clubes desde futbol-argentino-data (ADR-014)."""

from pathlib import Path

import pandas as pd
import pytest

from horizonte_de_gol.infrastructure.data_loaders.futbol_argentino import (
    CLUBES,
    COLUMNAS_DESTINO,
    FutbolArgentinoInvalidoError,
    convertir_futbol_argentino,
    importar_futbol_argentino,
)
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.web.nombres import NOMBRES_CLUBES

WIKI = "https://es.wikipedia.org/wiki/Torneo_Clausura_2026"
BASE = {
    "date": "2026-12-06",
    "time": "19:00",
    "home_team": "River Plate",
    "away_team": "Independiente",
    "home_score": "6",
    "away_score": "1",
    "tournament": "Primera Division - Clausura",
    "phase": "zonas",
    "neutral": "false",
    "source": WIKI,
    "status": "",
}


def _origen(*cambios: dict[str, str]) -> pd.DataFrame:
    return pd.DataFrame([BASE | c for c in cambios])


def test_convierte_al_esquema_del_historico() -> None:
    final = {"date": "2026-12-12", "phase": "eliminacion", "neutral": "true"}
    df = convertir_futbol_argentino(_origen(final, {})).partidos
    assert tuple(df.columns) == COLUMNAS_DESTINO
    assert df.to_dict("records")[0] == {
        "date": "2026-12-06",
        "home_team": "River Plate",
        "away_team": "Independiente",
        "home_score": 6,
        "away_score": 1,
        "tournament": "Primera Division - Clausura",
        "city": "",
        "country": "Argentina",
        "neutral": "FALSE",
        "time": "19:00",
        "phase": "zonas",
        "source": WIKI,
    }
    segundo = df.to_dict("records")[1]
    assert (segundo["date"], segundo["phase"], segundo["neutral"]) == (
        "2026-12-12",
        "eliminacion",
        "TRUE",
    )


def test_solo_entra_primera_desde_2012() -> None:
    df = convertir_futbol_argentino(
        _origen(
            {},
            {"tournament": "Copa de la Liga", "date": "2024-03-01"},
            {"tournament": "Primera B"},
            {"tournament": "Primera Nacional"},
            {"tournament": "Copa Argentina"},
            {"date": "2011-12-31"},
        )
    ).partidos
    assert df["tournament"].tolist() == ["Copa de la Liga", "Primera Division - Clausura"]


def test_deja_afuera_otras_fuentes_y_partidos_no_terminados_e_informa_cuantos() -> None:
    r = convertir_futbol_argentino(
        _origen(
            {},
            {"date": "2026-12-01", "source": f"{WIKI} + https://www.rsssf.org/x.html"},
            {"date": "2026-12-02", "status": "suspendido"},
            {"date": "2026-12-03", "status": "escritorio"},
        )
    )
    assert len(r.partidos) == 1
    assert r.excluidos_por_fuente == 1
    assert r.excluidos_por_estado == 2


def test_una_fuente_que_no_es_wikipedia_no_entra() -> None:
    r = convertir_futbol_argentino(
        _origen({}, {"date": "2026-12-01", "source": "https://www.rsssf.org/x.html"})
    )
    assert (len(r.partidos), r.excluidos_por_fuente) == (1, 1)


def test_sin_hora_queda_vacia() -> None:
    df = convertir_futbol_argentino(_origen({"time": ""})).partidos
    assert df.loc[0, "time"] == ""


@pytest.mark.parametrize(
    ("cambio", "mensaje"),
    [
        ({"home_score": "-1"}, "goles"),
        ({"home_score": ""}, "goles"),
        ({"away_score": "1.5"}, "goles"),
        ({"date": "2026-02-31"}, "fecha"),
        ({"date": "06/12/2026"}, "fecha"),
        ({"time": "25:00"}, "hora"),
        ({"away_team": "River Plate"}, "si mismo"),
        ({"away_team": "Club Inventado"}, "Club Inventado"),
        ({"neutral": "quizas"}, "neutral"),
        ({"phase": "otra"}, "fase"),
        ({"status": "anulado"}, "estado"),
    ],
)
def test_rechaza_datos_imposibles(cambio: dict[str, str], mensaje: str) -> None:
    with pytest.raises(FutbolArgentinoInvalidoError, match=mensaje):
        convertir_futbol_argentino(_origen(cambio))


def test_rechaza_partidos_repetidos() -> None:
    with pytest.raises(FutbolArgentinoInvalidoError, match="repetidos"):
        convertir_futbol_argentino(_origen({}, {"home_score": "2"}))


def test_rechaza_columnas_faltantes_y_origen_sin_partidos() -> None:
    with pytest.raises(FutbolArgentinoInvalidoError, match="faltan columnas"):
        convertir_futbol_argentino(pd.DataFrame({"date": ["2026-12-06"]}))
    with pytest.raises(FutbolArgentinoInvalidoError, match="ningun partido"):
        convertir_futbol_argentino(_origen({"tournament": "Primera B"}))


def test_importar_junta_las_temporadas_en_un_csv_que_lee_el_historico(tmp_path: Path) -> None:
    origen = tmp_path / "data"
    origen.mkdir()
    _origen({"date": "2025-08-01"}).to_csv(origen / "partidos-2025.csv", index=False)
    _origen({}, {"date": "2026-12-12", "neutral": "true"}).to_csv(
        origen / "partidos-2026.csv", index=False
    )
    salida = tmp_path / "clubes" / "argentina.csv"
    assert len(importar_futbol_argentino(origen, salida).partidos) == 3
    jugados = cargar_partidos_jugados(salida)
    assert jugados["tipo_sede"].tolist() == ["local", "local", "neutral"]


def test_importar_exige_los_csv(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        importar_futbol_argentino(tmp_path, tmp_path / "s.csv")


def test_el_dataset_del_repo_respeta_la_tabla_de_clubes() -> None:
    df = pd.read_csv("data/raw/clubes/argentina.csv")
    assert tuple(df.columns) == COLUMNAS_DESTINO
    assert set(df["home_team"]) | set(df["away_team"]) <= CLUBES
    assert set(NOMBRES_CLUBES) <= CLUBES
    assert df["source"].str.startswith("https://es.wikipedia.org/").all()
