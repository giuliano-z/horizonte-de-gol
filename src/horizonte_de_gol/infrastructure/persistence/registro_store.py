"""Archivos del registro publico de pronosticos (RF-023 a RF-025, ADR-015).

    datos/argentina.csv                   dataset de clubes al dia
    pronosticos/<torneo>/<tanda>.json     un archivo por tanda; no se modifica nunca
    historial.json                        agregado que lee la web; se recalcula entero
    README.md                             que es esto y con que licencia

Cada tanda lleva un numero correlativo y la huella del archivo anterior (R3).
"""

import hashlib
import json
import subprocess
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from horizonte_de_gol.domain.entities import PrediccionWDL, TipoSede
from horizonte_de_gol.domain.pronosticos.calendario import Cruce, Tanda, Torneo
from horizonte_de_gol.domain.pronosticos.pronostico import Pronostico, TandaPublicada
from horizonte_de_gol.domain.pronosticos.puntaje import HORA_ARGENTINA

MARGEN_DEL_SELLO = timedelta(minutes=15)
"""Diferencia maxima entre la hora publicada y la del commit que creo el archivo."""

SHA256 = r"^[0-9a-f]{64}$"


class RegistroInvalidoError(ValueError):
    """El registro no respeta el esquema, la cadena de huellas o la inmutabilidad."""


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _ModeloSchema(_Estricto):
    nivel: str
    codigo: str = Field(pattern=r"^[0-9a-f]{40}$")
    config_sha256: str = Field(pattern=SHA256)
    dataset_sha256: str = Field(pattern=SHA256)
    corte: date
    datos_hasta: date
    corrida: str = Field(pattern=r"^https://\S+$")


class _PronosticoSchema(_Estricto):
    local: str
    visitante: str
    sede: TipoSede
    p_local: float = Field(ge=0, le=1)
    p_empate: float = Field(ge=0, le=1)
    p_visitante: float = Field(ge=0, le=1)
    goles_local: float = Field(gt=0)
    goles_visitante: float = Field(gt=0)
    marcador: tuple[int, int]
    pocos_datos: list[str]


class _TandaSchema(_Estricto):
    esquema: int = Field(ge=1, le=1)
    numero: int = Field(ge=1)
    torneo: str
    torneo_nombre: str
    tanda: str
    nombre: str
    fecha: date
    publicado: AwareDatetime
    anterior: str | None = Field(pattern=SHA256)
    modelo: _ModeloSchema
    partidos: list[_PronosticoSchema]
    no_publicados: list[tuple[str, str]]


@dataclass(frozen=True)
class OrigenModelo:
    """Con que se calculo una tanda: alcanza para repetir la cuenta (R3, R6)."""

    codigo: str
    config_sha256: str
    dataset_sha256: str
    corte: date
    datos_hasta: date
    corrida: str


@dataclass(frozen=True)
class ArchivoTanda:
    ruta: Path
    """Relativa a la raiz del registro."""
    numero: int
    sha256: str
    anterior: str | None
    fecha: date
    datos_hasta: date
    contenido: TandaPublicada


def huella(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ruta_de(torneo: str, tanda: str) -> Path:
    return Path("pronosticos") / torneo / f"{tanda}.json"


def escribir_json(path: Path, datos: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(datos, indent=2, ensure_ascii=False, allow_nan=False)
    path.write_text(texto + "\n", encoding="utf-8")


def escribir_tanda(
    raiz: Path,
    previos: tuple[ArchivoTanda, ...],
    torneo: Torneo,
    tanda: Tanda,
    contenido: TandaPublicada,
    origen: OrigenModelo,
) -> Path:
    """Escribe el archivo nuevo, encadenado al ultimo de `previos`. Devuelve su ruta relativa.

    Raises:
        RegistroInvalidoError: si el archivo ya existe (N1: no se toca).
    """
    ruta = ruta_de(torneo.id, tanda.id)
    if (raiz / ruta).exists():
        raise RegistroInvalidoError(f"'{ruta}' ya esta publicado y no se modifica")
    archivo = _TandaSchema(
        esquema=1,
        numero=len(previos) + 1,
        torneo=torneo.id,
        torneo_nombre=torneo.nombre,
        tanda=tanda.id,
        nombre=tanda.nombre,
        fecha=tanda.fecha,
        publicado=contenido.publicado,
        anterior=previos[-1].sha256 if previos else None,
        modelo=_ModeloSchema(nivel="0+1", **asdict(origen)),
        partidos=[
            _PronosticoSchema(
                local=p.cruce.local,
                visitante=p.cruce.visitante,
                sede=tanda.sede,
                p_local=p.prediccion.p_w,
                p_empate=p.prediccion.p_d,
                p_visitante=p.prediccion.p_l,
                goles_local=p.goles_local,
                goles_visitante=p.goles_visitante,
                marcador=p.marcador,
                pocos_datos=list(p.pocos_datos),
            )
            for p in contenido.pronosticos
        ],
        no_publicados=[(c.local, c.visitante) for c in contenido.no_publicados],
    )
    escribir_json(raiz / ruta, archivo.model_dump(mode="json"))
    return ruta


def _leer_tanda(raiz: Path, path: Path) -> ArchivoTanda:
    ruta = path.relative_to(raiz)
    crudo = path.read_bytes()
    try:
        s = _TandaSchema.model_validate_json(crudo)
        contenido = TandaPublicada(
            torneo=s.torneo,
            tanda=s.tanda,
            publicado=s.publicado,
            pronosticos=tuple(
                Pronostico(
                    cruce=Cruce(p.local, p.visitante),
                    prediccion=PrediccionWDL(p.p_local, p.p_empate, p.p_visitante),
                    goles_local=p.goles_local,
                    goles_visitante=p.goles_visitante,
                    marcador=p.marcador,
                    pocos_datos=tuple(p.pocos_datos),
                )
                for p in s.partidos
            ),
            no_publicados=tuple(Cruce(*c) for c in s.no_publicados),
        )
    except (ValidationError, ValueError) as e:
        raise RegistroInvalidoError(f"'{ruta}' no respeta el esquema: {e}") from None
    if ruta != ruta_de(s.torneo, s.tanda):
        raise RegistroInvalidoError(f"'{ruta}' dice ser {s.torneo}/{s.tanda}")
    return ArchivoTanda(
        ruta=ruta,
        numero=s.numero,
        sha256=hashlib.sha256(crudo).hexdigest(),
        anterior=s.anterior,
        fecha=s.fecha,
        datos_hasta=s.modelo.datos_hasta,
        contenido=contenido,
    )


def leer_tandas(raiz: Path) -> tuple[ArchivoTanda, ...]:
    """Las tandas publicadas, en orden, con la cadena de huellas verificada (R18).

    Raises:
        RegistroInvalidoError: si un archivo es invalido, falta un numero o una huella no cierra.
    """
    archivos = [_leer_tanda(raiz, p) for p in (raiz / "pronosticos").rglob("*") if p.is_file()]
    archivos.sort(key=lambda a: a.numero)
    if [a.numero for a in archivos] != list(range(1, len(archivos) + 1)):
        raise RegistroInvalidoError("la numeracion de las tandas tiene huecos o repetidos")
    anterior: ArchivoTanda | None = None
    for archivo in archivos:
        if archivo.anterior != (anterior.sha256 if anterior else None):
            raise RegistroInvalidoError(f"'{archivo.ruta}' no cierra con la huella anterior")
        if anterior and archivo.contenido.publicado <= anterior.contenido.publicado:
            raise RegistroInvalidoError(f"'{archivo.ruta}' es anterior a la tanda previa")
        if archivo.contenido.publicado.astimezone(HORA_ARGENTINA).date() > archivo.fecha:
            raise RegistroInvalidoError(f"'{archivo.ruta}' se publico despues de su fecha (N9)")
        anterior = archivo
    return tuple(archivos)


def _git(raiz: Path, *args: str) -> str:
    # Comando fijo y sin shell; las rutas ya pasaron por el esquema.
    r = subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise RegistroInvalidoError(f"git {args[0]} fallo en '{raiz}': {r.stderr.strip()}")
    return r.stdout.strip()


def verificar_historial_git(raiz: Path, archivos: tuple[ArchivoTanda, ...]) -> None:
    """Cada tanda tiene un solo commit, el que la creo, a la hora que dice (R18, N2).

    Raises:
        RegistroInvalidoError: si el clon no tiene el historial completo, hay cambios sin
            commitear, un pronostico se modifico, se borro o se publico a otra hora, o algun
            commit dice ser anterior al que lo precede.
    """
    if _git(raiz, "rev-parse", "--is-shallow-repository") != "false":
        raise RegistroInvalidoError("hace falta el historial completo: git fetch --unshallow")
    if cambios := _git(raiz, "status", "--porcelain", "--", "pronosticos"):
        raise RegistroInvalidoError(f"hay pronosticos sin commitear o cambiados:\n{cambios}")
    horas = [
        datetime.fromisoformat(h)
        for h in _git(raiz, "log", "--reverse", "--topo-order", "--format=%cI").splitlines()
    ]
    if horas != sorted(horas):
        raise RegistroInvalidoError("hay commits con fecha anterior al que los precede")
    tocados = _git(
        raiz,
        "log",
        "--full-history",
        "-m",
        "--no-renames",
        "--diff-filter=a",
        "--format=%h",
        "--name-status",
        "--",
        "pronosticos",
    )
    if tocados:
        raise RegistroInvalidoError(f"hay pronosticos modificados o borrados:\n{tocados}")
    for archivo in archivos:
        commits = _git(
            raiz, "log", "--full-history", "--no-renames", "--format=%cI", "--", str(archivo.ruta)
        ).splitlines()
        if len(commits) != 1:
            raise RegistroInvalidoError(f"'{archivo.ruta}' tiene {len(commits)} commits, no uno")
        demora = datetime.fromisoformat(commits[0]) - archivo.contenido.publicado
        if not timedelta(0) <= demora <= MARGEN_DEL_SELLO:
            raise RegistroInvalidoError(
                f"'{archivo.ruta}' dice {archivo.contenido.publicado.isoformat()} y su commit "
                f"es de {commits[0]}"
            )
