"""Importa la Primera argentina de futbol-argentino-data al formato del historico (ADR-014).

https://github.com/rhinoah/futbol-argentino-data publica un CSV por temporada
(`data/partidos-AAAA.csv`) armado desde Wikipedia en español, con licencia CC BY-SA 4.0.
Aca quedan solo los partidos de Primera que salen de Wikipedia y se jugaron completos,
con las columnas del dataset de selecciones mas la hora, la fase y la pagina de origen.
"""

import re
from dataclasses import dataclass
from datetime import date, time
from pathlib import Path

import pandas as pd

from horizonte_de_gol.domain.pronosticos.calendario import Fase
from horizonte_de_gol.domain.pronosticos.puntaje import PartidoFuente

COLUMNAS_ORIGEN = (
    "date",
    "time",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "tournament",
    "phase",
    "neutral",
    "source",
    "status",
)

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
    "time",
    "phase",
    "source",
)

DESDE = "2012-01-01"
TORNEOS = r"(?:Primera Division|Copa de la Liga)(?: - .+)?"
FUENTE_ACEPTADA = r"https://es\.wikipedia\.org/\S+"
"""Una sola pagina de Wikipedia. Con " + " la fila suma otra fuente, con condiciones propias."""

FASES = frozenset({"zonas", "eliminacion"})
ESTADOS = frozenset({"", "suspendido", "escritorio", "no disputado"})

CLUBES = frozenset(
    {
        "Aldosivi",
        "All Boys",
        "Argentinos Juniors",
        "Arsenal",
        "Atlético Tucumán",
        "Atlético de Rafaela",
        "Banfield",
        "Barracas Central",
        "Belgrano",
        "Boca Juniors",
        "Central Córdoba (SdE)",
        "Chacarita Juniors",
        "Colón",
        "Crucero del Norte",
        "Defensa y Justicia",
        "Deportivo Madryn",
        "Deportivo Riestra",
        "Estudiantes (LP)",
        "Estudiantes (RC)",
        "Gimnasia y Esgrima (LP)",
        "Gimnasia y Esgrima (M)",
        "Godoy Cruz",
        "Huracán",
        "Independiente",
        "Independiente Rivadavia",
        "Instituto",
        "Lanús",
        "Newell's Old Boys",
        "Nueva Chicago",
        "Olimpo",
        "Patronato",
        "Platense",
        "Quilmes",
        "Racing Club",
        "River Plate",
        "Rosario Central",
        "San Lorenzo",
        "San Martín (SJ)",
        "San Martín (T)",
        "Sarmiento (J)",
        "Talleres (C)",
        "Temperley",
        "Tigre",
        "Unión",
        "Vélez Sarsfield",
    }
)
"""Clubes de Primera desde 2012, tal como los escribe la fuente. Un nombre nuevo es un error
hasta que se agrega aca: puede ser un ascendido o el mismo club escrito de otra forma."""


class FutbolArgentinoInvalidoError(ValueError):
    """El origen no tiene las columnas esperadas o trae datos imposibles."""


@dataclass(frozen=True)
class Conversion:
    partidos: pd.DataFrame
    excluidos_por_fuente: int
    excluidos_por_estado: int


def _es_fecha(valor: str) -> bool:
    try:
        return date.fromisoformat(valor).isoformat() == valor
    except ValueError:
        return False


def _es_hora(valor: str) -> bool:
    if valor == "":
        return True
    try:
        return re.fullmatch(r"\d\d:\d\d", valor) is not None and bool(time.fromisoformat(valor))
    except ValueError:
        return False


def _exigir(valido: pd.Series, datos: pd.DataFrame, que: str) -> None:
    if not valido.all():
        ejemplos = datos.loc[~valido, ["date", "home_team", "away_team"]].head(3)
        raise FutbolArgentinoInvalidoError(f"{que}: {ejemplos.to_dict('records')}")


def convertir_futbol_argentino(origen: pd.DataFrame) -> Conversion:
    """Convierte las filas de futbol-argentino-data (todo texto, vacios como "") al historico.

    Los goles incluyen el alargue, como en el origen.

    Raises:
        FutbolArgentinoInvalidoError: si faltan columnas, no hay partidos de Primera, un club
            no esta en CLUBES, hay fechas, horas, goles, fases o estados imposibles, o
            partidos repetidos.
    """
    faltan = [c for c in COLUMNAS_ORIGEN if c not in origen.columns]
    if faltan:
        raise FutbolArgentinoInvalidoError(f"faltan columnas en el origen: {faltan}")
    primera = origen["tournament"].str.fullmatch(TORNEOS)
    datos = origen.loc[primera, list(COLUMNAS_ORIGEN)]
    _exigir(datos["date"].map(_es_fecha).astype(bool), datos, "fecha ilegible")
    datos = datos[datos["date"] >= DESDE]
    if datos.empty:
        raise FutbolArgentinoInvalidoError("el origen no trae ningun partido de Primera")

    _exigir(datos["status"].isin(ESTADOS), datos, "estado desconocido")
    de_wikipedia = datos["source"].str.fullmatch(FUENTE_ACEPTADA)
    completo = datos["status"] == ""
    excluidos_por_fuente = int((~de_wikipedia).sum())
    excluidos_por_estado = int((de_wikipedia & ~completo).sum())
    datos = datos[de_wikipedia & completo]

    desconocidos = sorted((set(datos["home_team"]) | set(datos["away_team"])) - CLUBES)
    if desconocidos:
        raise FutbolArgentinoInvalidoError(f"clubes que no estan en la tabla: {desconocidos}")
    _exigir(datos["home_team"] != datos["away_team"], datos, "un equipo contra si mismo")
    _exigir(datos["time"].map(_es_hora).astype(bool), datos, "hora ilegible")
    _exigir(datos["phase"].isin(FASES), datos, "fase desconocida")
    _exigir(datos["neutral"].isin({"true", "false"}), datos, "neutral ilegible")
    for columna in ("home_score", "away_score"):
        _exigir(datos[columna].str.fullmatch(r"\d{1,2}"), datos, "goles ilegibles")

    partidos = datos.assign(
        home_score=datos["home_score"].astype(int),
        away_score=datos["away_score"].astype(int),
        neutral=datos["neutral"].str.upper(),
        city="",
        country="Argentina",
    )[list(COLUMNAS_DESTINO)]
    clave = ["date", "home_team", "away_team"]
    _exigir(~partidos.duplicated(clave, keep=False), partidos, "partidos repetidos")
    return Conversion(
        partidos=partidos.sort_values(clave, kind="stable").reset_index(drop=True),
        excluidos_por_fuente=excluidos_por_fuente,
        excluidos_por_estado=excluidos_por_estado,
    )


def importar_futbol_argentino(origen: Path, salida: Path) -> Conversion:
    """Lee los `partidos-AAAA.csv` del directorio `origen`, los convierte y escribe `salida`.

    Raises:
        FileNotFoundError: si `origen` no tiene ningun `partidos-AAAA.csv`.
        FutbolArgentinoInvalidoError: si el contenido no es valido.
    """
    archivos = sorted(origen.glob("partidos-[0-9][0-9][0-9][0-9].csv"))
    if not archivos:
        raise FileNotFoundError(f"no hay archivos partidos-AAAA.csv en '{origen}'")
    temporadas = [
        pd.read_csv(a, encoding="utf-8", dtype=str, keep_default_na=False) for a in archivos
    ]
    # Una columna que falta en una sola temporada quedaria tapada por las demas al concatenar.
    for archivo, temporada in zip(archivos, temporadas, strict=True):
        if faltan := [c for c in COLUMNAS_ORIGEN if c not in temporada.columns]:
            raise FutbolArgentinoInvalidoError(f"faltan columnas en {archivo.name}: {faltan}")
    conversion = convertir_futbol_argentino(pd.concat(temporadas, ignore_index=True))
    salida.parent.mkdir(parents=True, exist_ok=True)
    conversion.partidos.to_csv(salida, index=False, lineterminator="\n")
    return conversion


def cargar_partidos_fuente(path: Path) -> tuple[PartidoFuente, ...]:
    """Los partidos de un CSV escrito por `importar_futbol_argentino`, para puntuar (RF-024)."""
    datos = pd.read_csv(path, dtype=str, keep_default_na=False)
    return tuple(
        PartidoFuente(
            torneo=f["tournament"],
            fase=Fase(f["phase"]),
            fecha=date.fromisoformat(f["date"]),
            hora=time.fromisoformat(f["time"]) if f["time"] else None,
            local=f["home_team"],
            visitante=f["away_team"],
            goles_local=int(f["home_score"]),
            goles_visitante=int(f["away_score"]),
        )
        for f in datos.to_dict("records")
    )
