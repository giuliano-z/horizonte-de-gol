"""Importacion de resultados de clubes desde football-data.co.uk (ADR-013)."""

from pathlib import Path

import pandas as pd
import pytest

from horizonte_de_gol.infrastructure.data_loaders.football_data import (
    COLUMNAS_DESTINO,
    FootballDataInvalidoError,
    convertir_football_data,
    importar_football_data,
)
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados

ARG = "America/Argentina/Buenos_Aires"

ENCABEZADO = "﻿Country,League,Season,Date,Time,Home,Away,HG,AG,Res,PSCH,MaxCH,,\n"


def _origen(*filas: str) -> pd.DataFrame:
    columnas = ["Country", "League", "Season", "Date", "Time", "Home", "Away", "HG", "AG"]
    return pd.DataFrame([f.split(",") for f in filas], columns=columnas)


def test_convierte_al_esquema_del_historico_con_fecha_local() -> None:
    """La hora del Reino Unido pasa a fecha argentina: 01:00 del 7/12 en Londres es el 6/12."""
    df = convertir_football_data(
        _origen(
            "Argentina,Liga Profesional,2026,07/12/2026,01:00,Rosario Central,Boca Juniors,2,0",
            "Argentina,Liga Profesional,2026,06/12/2026,22:00,River Plate,Independiente,6,1",
        ),
        ARG,
    )
    assert list(df.columns) == list(COLUMNAS_DESTINO)
    assert df.to_dict("records") == [
        {
            "date": "2026-12-06",
            "home_team": "River Plate",
            "away_team": "Independiente",
            "home_score": 6,
            "away_score": 1,
            "tournament": "Liga Profesional",
            "city": "",
            "country": "Argentina",
            "neutral": "FALSE",
        },
        {
            "date": "2026-12-06",
            "home_team": "Rosario Central",
            "away_team": "Boca Juniors",
            "home_score": 2,
            "away_score": 0,
            "tournament": "Liga Profesional",
            "city": "",
            "country": "Argentina",
            "neutral": "FALSE",
        },
    ]


def test_horario_de_verano_britanico() -> None:
    """En julio Londres esta en UTC+1: 00:30 alla son las 20:30 del dia anterior aca."""
    df = convertir_football_data(
        _origen("Argentina,Liga Profesional,2026,15/07/2026,00:30,Tigre,Lanus,1,1"), ARG
    )
    assert df.loc[0, "date"] == "2026-07-14"


def test_normaliza_nombres_escritos_de_dos_formas() -> None:
    df = convertir_football_data(
        _origen("Argentina,Liga Profesional,2015,01/03/2015,20:00,Colon Santa FE,Tigre,0,0"), ARG
    )
    assert df.loc[0, "home_team"] == "Colon Santa Fe"


@pytest.mark.parametrize(
    "fila",
    [
        "Argentina,Liga Profesional,2026,06/12/2026,22:00,River Plate,Independiente,-1,0",
        "Argentina,Liga Profesional,2026,06/12/2026,22:00,River Plate,Independiente,x,0",
        "Argentina,Liga Profesional,2026,31/02/2026,22:00,River Plate,Independiente,1,0",
        "Argentina,Liga Profesional,2026,06/12/2026,22:00,River Plate,River Plate,1,0",
    ],
)
def test_rechaza_datos_imposibles(fila: str) -> None:
    with pytest.raises(FootballDataInvalidoError):
        convertir_football_data(_origen(fila), ARG)


def test_rechaza_partidos_repetidos() -> None:
    fila = "Argentina,Liga Profesional,2026,06/12/2026,22:00,River Plate,Independiente,6,1"
    with pytest.raises(FootballDataInvalidoError, match="repetidos"):
        convertir_football_data(_origen(fila, fila), ARG)


def test_rechaza_columnas_faltantes() -> None:
    with pytest.raises(FootballDataInvalidoError, match="faltan columnas"):
        convertir_football_data(pd.DataFrame({"Home": ["A"]}), ARG)


def test_importar_escribe_un_csv_que_lee_el_cargador_del_historico(tmp_path: Path) -> None:
    """Las cuotas y columnas vacias del origen se descartan sin romper la lectura."""
    origen = tmp_path / "ARG.csv"
    origen.write_text(
        ENCABEZADO + "Argentina,Liga Profesional ,2012/2013,03/08/2012,23:00,Arsenal Sarandi,"
        "Union de Santa Fe,1,0,H,1.9,1.9,,\n"
        + "Argentina,Copa De La Liga Profesional,2024,10/05/2024,23:00,River Plate,"
        "Rosario Central,2,1,H,,,,\n",
        encoding="utf-8",
    )
    salida = tmp_path / "clubes" / "argentina.csv"
    assert importar_football_data(origen, salida, ARG) == 2
    jugados = cargar_partidos_jugados(salida)
    assert len(jugados) == 2
    assert set(jugados["torneo"]) == {"Liga Profesional", "Copa De La Liga Profesional"}


def test_importar_exige_el_archivo(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        importar_football_data(tmp_path / "no.csv", tmp_path / "s.csv", ARG)
