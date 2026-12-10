"""Carga y validacion de datasets historicos. RF-001, RNF-009."""

from datetime import date
from pathlib import Path

import pandas as pd

COLUMNAS_REQUERIDAS = [
    "fecha",
    "equipo_local",
    "equipo_visitante",
    "goles_local",
    "goles_visitante",
    "tipo_sede",
]

COLUMNA_TORNEO = "torneo"
"""Competicion del partido ("Friendly", "FIFA World Cup"...). Va despues de las requeridas."""

# Columnas esperadas en el CSV de Kaggle (formato internacional)
_COLUMNAS_KAGGLE = [
    "date",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "tournament",
    "city",
    "country",
    "neutral",
]

# Mapeo de columnas Kaggle -> columnas requeridas
_MAPEO_COLUMNAS = {
    "date": "fecha",
    "home_team": "equipo_local",
    "away_team": "equipo_visitante",
    "home_score": "goles_local",
    "away_score": "goles_visitante",
}

# Columnas críticas que no pueden tener nulos (RNF-009)
_COLUMNAS_CRITICAS = ["date", "home_team", "away_team", "home_score", "away_score", "neutral"]


def cargar_historico(path: Path, incluir_sin_resultado: bool = False) -> pd.DataFrame:
    """Carga un CSV de partidos historicos y valida su esquema (RNF-009).

    El CSV debe tener las columnas del formato Kaggle:
      date, home_team, away_team, home_score, away_score,
      tournament, city, country, neutral

    Por default valida que TODAS las columnas criticas esten pobladas
    (RNF-009). Si el dataset incluye partidos futuros aun no jugados
    (ej. fixtures del Mundial 2026), pasar incluir_sin_resultado=True
    para aceptar nulos solo en home_score/away_score.

    Args:
        path: ruta al CSV.
        incluir_sin_resultado: si True, acepta filas con score nulo
            (partidos futuros). Si False (default), rechaza cualquier
            fila con nulos en columnas criticas.

    Devuelve un DataFrame con las columnas renombradas segun COLUMNAS_REQUERIDAS
    y ordenado cronologicamente por fecha ascendente (stable sort).

    Lanza ValueError si:
      - Faltan columnas esperadas en el CSV (RNF-009).
      - Hay valores nulos en columnas criticas (RNF-009), a menos que
        incluir_sin_resultado=True, en cuyo caso solo se rechazan nulos
        en (date, home_team, away_team, neutral).
    """
    # --- Validacion de columnas ---
    try:
        raw = pd.read_csv(path, nrows=0)  # solo header
    except FileNotFoundError:
        raise FileNotFoundError(f"Archivo no encontrado: {path}") from None

    columnas_presentes = set(raw.columns)
    columnas_esperadas = set(_COLUMNAS_KAGGLE)
    columnas_faltantes = columnas_esperadas - columnas_presentes
    if columnas_faltantes:
        raise ValueError(
            f"Columnas faltantes en el dataset: {sorted(columnas_faltantes)}. "
            f"Esperadas: {sorted(_COLUMNAS_KAGGLE)}"
        )

    # --- Carga completa ---
    df = pd.read_csv(path)

    # --- Validacion de nulos en columnas criticas (RNF-009) ---
    if incluir_sin_resultado:
        # Solo rechazar nulos en columnas siempre obligatorias
        columnas_siempre_obligatorias = ["date", "home_team", "away_team", "neutral"]
        nulos = df[columnas_siempre_obligatorias].isnull()
        if nulos.any().any():
            filas_con_nulos = nulos.any(axis=1)
            indices = df.index[filas_con_nulos].tolist()
            raise ValueError(
                f"Valores nulos encontrados en columnas obligatorias del dataset "
                f"({', '.join(columnas_siempre_obligatorias)}). Filas afectadas: {indices}"
            )
    else:
        nulos = df[_COLUMNAS_CRITICAS].isnull()
        if nulos.any().any():
            filas_con_nulos = nulos.any(axis=1)
            indices = df.index[filas_con_nulos].tolist()
            raise ValueError(
                f"Valores nulos encontrados en columnas criticas del dataset "
                f"({', '.join(_COLUMNAS_CRITICAS)}). Filas afectadas: {indices}"
            )

    # --- Parseo de neutral -> tipo_sede ---
    # El CSV viene con TRUE/FALSE (bool). Lo mapeamos a "neutral"/"local".
    df["tipo_sede"] = df["neutral"].apply(
        lambda x: "neutral" if x is True or str(x).upper() == "TRUE" else "local"
    )

    # --- Parseo de date -> datetime.date ---
    df["fecha"] = pd.to_datetime(df["date"]).dt.date

    # --- Renombrar columnas restantes ---
    df["equipo_local"] = df["home_team"]
    df["equipo_visitante"] = df["away_team"]
    df["goles_local"] = df["home_score"].astype(float)
    df["goles_visitante"] = df["away_score"].astype(float)

    df[COLUMNA_TORNEO] = df["tournament"].fillna("").astype(str)

    # --- Seleccionar las columnas requeridas y la competicion ---
    resultado = df[[*COLUMNAS_REQUERIDAS, COLUMNA_TORNEO]].copy()

    # --- Ordenar cronologicamente (stable sort) ---
    resultado = resultado.sort_values("fecha", kind="stable", ignore_index=True)

    return resultado


def cargar_partidos_jugados(path: Path) -> pd.DataFrame:
    """Historico validado (RNF-009) con solo los partidos que ya tienen resultado.

    Acepta partidos futuros en el CSV (sin goles) y los descarta; los goles
    quedan como enteros. Orden cronologico estable.

    Raises:
        ValueError: si hay partidos sin resultado con fecha anterior al ultimo
            partido jugado. Un hueco en el pasado no es un fixture futuro: es
            un dato faltante y se rechaza (RNF-009) en vez de descartarlo.
    """
    df = cargar_historico(path, incluir_sin_resultado=True)
    sin_resultado = df["goles_local"].isna() | df["goles_visitante"].isna()
    if sin_resultado.any() and not sin_resultado.all():
        ultimo_jugado = df.loc[~sin_resultado, "fecha"].max()
        huecos = df[sin_resultado & (df["fecha"] < ultimo_jugado)]
        if not huecos.empty:
            primero = huecos.iloc[0]
            raise ValueError(
                f"{path}: {len(huecos)} partido(s) sin resultado anteriores al "
                f"ultimo partido jugado ({ultimo_jugado}); el primero es "
                f"{primero['fecha']} {primero['equipo_local']} vs "
                f"{primero['equipo_visitante']}. Corregi el dataset."
            )
    jugados = df[~sin_resultado].copy()
    jugados["goles_local"] = jugados["goles_local"].astype(int)
    jugados["goles_visitante"] = jugados["goles_visitante"].astype(int)
    return jugados.reset_index(drop=True)


def cargar_definiciones_por_penales(path: Path) -> dict[tuple[date, str, str], str]:
    """(fecha, local, visitante) -> ganador de la tanda de penales (shootouts.csv, ADR-005).

    Raises:
        FileNotFoundError: si no existe el archivo.
        ValueError: si faltan columnas o hay ganadores vacios.
    """
    if not path.exists():
        raise FileNotFoundError(f"Archivo no encontrado: {path}")
    df = pd.read_csv(path)
    faltantes = {"date", "home_team", "away_team", "winner"} - set(df.columns)
    if faltantes:
        raise ValueError(f"Columnas faltantes en {path}: {sorted(faltantes)}")
    if df["winner"].isnull().any():
        raise ValueError(f"{path} tiene tandas de penales sin ganador.")
    return {
        (date.fromisoformat(str(f)), str(local), str(visitante)): str(ganador)
        for f, local, visitante, ganador in df[
            ["date", "home_team", "away_team", "winner"]
        ].itertuples(index=False, name=None)
    }
