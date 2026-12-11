"""Importa resultados de clubes de football-data.co.uk al formato del historico (ADR-013).

football-data.co.uk publica un CSV por liga ("new/ARG.csv" para la Liga Profesional
argentina) con fecha y hora del Reino Unido, equipos, goles y cuotas. Aca se queda
solo con el resultado (fecha local, equipos y goles) y lo escribe con las mismas
columnas que el dataset de selecciones, para que todo el motor lo lea igual.
"""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

COLUMNAS_ORIGEN = ("Country", "League", "Season", "Date", "Time", "Home", "Away", "HG", "AG")
"""Columnas del CSV de football-data.co.uk que hacen falta. Las cuotas se descartan."""

COLUMNAS_DESTINO = (
    "date",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "tournament",
    "city",
    "country",
    "neutral",
)

ZONA_ORIGEN = ZoneInfo("Europe/London")
"""football-data.co.uk da la hora del Reino Unido."""

NOMBRES_NORMALIZADOS = {"Colon Santa FE": "Colon Santa Fe"}
"""El mismo club escrito de dos formas en el origen."""


class FootballDataInvalidoError(ValueError):
    """El CSV de origen no tiene las columnas esperadas o tiene datos imposibles."""


def convertir_football_data(origen: pd.DataFrame, zona_local: str) -> pd.DataFrame:
    """Convierte el CSV de football-data.co.uk al esquema del historico.

    Args:
        origen: el CSV tal como lo publica football-data.co.uk.
        zona_local: zona horaria del pais (p. ej. "America/Argentina/Buenos_Aires"):
            la fecha del partido es la del lugar donde se jugo.

    Returns:
        DataFrame con COLUMNAS_DESTINO, ordenado por fecha. `neutral` es FALSE:
        el origen no dice si se jugo en cancha neutral.

    Raises:
        FootballDataInvalidoError: si faltan columnas, hay nulos, goles negativos,
            fechas que no se pueden leer o partidos duplicados.
    """
    origen = origen.rename(columns=lambda c: str(c).strip().lstrip("﻿"))
    faltan = [c for c in COLUMNAS_ORIGEN if c not in origen.columns]
    if faltan:
        raise FootballDataInvalidoError(f"faltan columnas en el CSV de origen: {faltan}")
    datos = origen[list(COLUMNAS_ORIGEN)].copy()
    if datos.isna().any().any():
        filas = datos[datos.isna().any(axis=1)].index.tolist()[:5]
        raise FootballDataInvalidoError(f"hay valores vacios en el CSV de origen (filas {filas})")
    for columna in ("Country", "League", "Home", "Away", "Time", "Date"):
        datos[columna] = datos[columna].astype(str).str.strip()
    for columna in ("Home", "Away"):
        datos[columna] = datos[columna].replace(NOMBRES_NORMALIZADOS)
    goles = datos[["HG", "AG"]].apply(pd.to_numeric, errors="coerce")
    if goles.isna().any().any() or (goles < 0).any().any() or (goles % 1 != 0).any().any():
        raise FootballDataInvalidoError("hay goles que no son enteros no negativos")
    if (datos["Home"] == datos["Away"]).any():
        raise FootballDataInvalidoError("hay partidos de un equipo contra si mismo")

    destino = ZoneInfo(zona_local)
    fechas = []
    for fecha, hora in zip(datos["Date"], datos["Time"], strict=True):
        try:
            inicio = datetime.strptime(f"{fecha} {hora}", "%d/%m/%Y %H:%M")
        except ValueError:
            raise FootballDataInvalidoError(
                f"fecha u hora ilegible en el CSV de origen: {fecha!r} {hora!r}"
            ) from None
        # Una hora ambigua o inexistente por el cambio de hora británico (madrugada de un
        # domingo de marzo u octubre) toma fold=0; nunca hay partidos a esa hora.
        fechas.append(inicio.replace(tzinfo=ZONA_ORIGEN).astimezone(destino).date().isoformat())

    salida = pd.DataFrame(
        {
            "date": fechas,
            "home_team": datos["Home"].to_numpy(),
            "away_team": datos["Away"].to_numpy(),
            "home_score": goles["HG"].astype(int).to_numpy(),
            "away_score": goles["AG"].astype(int).to_numpy(),
            "tournament": datos["League"].to_numpy(),
            "city": "",
            "country": datos["Country"].to_numpy(),
            "neutral": "FALSE",
        },
        columns=list(COLUMNAS_DESTINO),
    )
    clave = ["date", "home_team", "away_team"]
    if salida.duplicated(clave).any():
        repetido = salida[salida.duplicated(clave, keep=False)].head(2).to_dict("records")
        raise FootballDataInvalidoError(f"hay partidos repetidos: {repetido}")
    return salida.sort_values(clave, kind="stable").reset_index(drop=True)


def importar_football_data(origen: Path, salida: Path, zona_local: str) -> int:
    """Lee el CSV de origen, lo convierte y lo escribe en `salida`. Devuelve cuantas filas.

    Raises:
        FileNotFoundError: si no existe `origen`.
        FootballDataInvalidoError: si el contenido no es valido.
    """
    if not origen.exists():
        raise FileNotFoundError(f"no existe el CSV de origen: {origen}")
    crudo = pd.read_csv(origen, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    crudo = crudo.replace("", pd.NA)
    convertido = convertir_football_data(crudo, zona_local)
    salida.parent.mkdir(parents=True, exist_ok=True)
    convertido.to_csv(salida, index=False, lineterminator="\n")
    return len(convertido)
