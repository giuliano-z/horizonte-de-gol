"""Calendario de un torneo y que tanda toca publicar (RF-023)."""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum

from horizonte_de_gol.domain.entities import PrediccionWDL, TipoSede

DIAS_DE_ANTICIPACION = 3
"""R1: el jueves, para una fecha de domingo."""


class Fase(str, Enum):
    """Como marca la fuente la etapa del torneo. En ELIMINACION el marcador suma el alargue."""

    ZONAS = "zonas"
    ELIMINACION = "eliminacion"


@dataclass(frozen=True)
class Cruce:
    local: str
    visitante: str

    @property
    def pareja(self) -> frozenset[str]:
        return frozenset({self.local, self.visitante})


@dataclass(frozen=True)
class Tanda:
    """Los partidos que se publican juntos: una fecha del torneo o una ronda de playoffs."""

    id: str
    nombre: str
    fecha: date
    fase: Fase
    sede: TipoSede
    cruces: tuple[Cruce, ...]

    def __post_init__(self) -> None:
        if not self.cruces:
            raise ValueError(f"la tanda '{self.id}' no tiene partidos")
        if self.sede is TipoSede.VISITANTE:
            raise ValueError(f"la tanda '{self.id}' tiene que ser de local o neutral")
        clubes = [c for cruce in self.cruces for c in (cruce.local, cruce.visitante)]
        if repetidos := sorted({c for c in clubes if clubes.count(c) > 1}):
            raise ValueError(f"la tanda '{self.id}' repite clubes: {repetidos}")


@dataclass(frozen=True)
class ResultadoCargado:
    """Resultado a los 90 minutos cargado a mano, con su fuente (R10)."""

    tanda: str
    cruce: Cruce
    fecha: date
    goles_local: int
    goles_visitante: int
    fuente: str
    detalle: str | None = None
    """Como se definio si hubo alargue o penales. No entra en el puntaje."""


@dataclass(frozen=True)
class Exclusion:
    """Partido que no puntua: anulado, suspendido o definido por escritorio (N11)."""

    tanda: str
    cruce: Cruce
    motivo: str
    fuente: str


@dataclass(frozen=True)
class Torneo:
    id: str
    nombre: str
    torneo_fuente: str
    desde: date
    hasta: date
    config_sha256: str
    referencia_historica: PrediccionWDL
    tandas: tuple[Tanda, ...]
    resultados: tuple[ResultadoCargado, ...]
    excluidos: tuple[Exclusion, ...]

    def __post_init__(self) -> None:
        ids = [t.id for t in self.tandas]
        if len(set(ids)) != len(ids):
            raise ValueError(f"'{self.id}' repite el id de una tanda")
        fechas = [t.fecha for t in self.tandas]
        if fechas != sorted(set(fechas)):
            raise ValueError(f"las tandas de '{self.id}' tienen que ir en orden, una por dia")
        if fechas and not self.desde <= fechas[0] <= fechas[-1] <= self.hasta:
            raise ValueError(f"'{self.id}' tiene tandas fuera de [{self.desde}, {self.hasta}]")
        for fase in Fase:
            # El resultado se busca por pareja y fase: tiene que haber un solo partido posible.
            parejas = [c.pareja for t in self.tandas if t.fase is fase for c in t.cruces]
            if len(set(parejas)) != len(parejas):
                raise ValueError(f"'{self.id}' repite una pareja en la fase {fase.value}")
        cruces = {(t.id, c) for t in self.tandas for c in t.cruces}
        for cargados in (self.resultados, self.excluidos):
            claves = [(x.tanda, x.cruce) for x in cargados]
            if len(set(claves)) != len(claves):
                raise ValueError(f"'{self.id}' carga dos veces el mismo partido")
            if ajenos := [k for k in claves if k not in cruces]:
                raise ValueError(
                    f"'{self.id}' carga partidos que no estan en el calendario: {ajenos}"
                )


def tanda_por_publicar(torneo: Torneo, publicadas: frozenset[str], hoy: date) -> Tanda | None:
    """La primera tanda sin publicar que se juega entre hoy y dentro de DIAS_DE_ANTICIPACION.

    De a una: cada archivo lleva la huella del anterior ya publicado (R3).
    """
    limite = hoy + timedelta(days=DIAS_DE_ANTICIPACION)
    return next(
        (t for t in torneo.tandas if t.id not in publicadas and hoy <= t.fecha <= limite), None
    )
