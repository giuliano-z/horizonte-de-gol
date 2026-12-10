"""Definicion de un torneo para el Monte Carlo (RF-010/011/012, ADR-009).

Se arma desde el YAML del torneo en infraestructura; el dominio solo valida
que la estructura sea coherente (constitucion §2: errores explicitos).
"""

import re
from dataclasses import dataclass
from datetime import date

from horizonte_de_gol.domain.entities.equipo import Equipo
from horizonte_de_gol.domain.entities.partido import Partido
from horizonte_de_gol.domain.entities.posicion_grupo import CriterioClasificacion

RONDAS = ("dieciseisavos", "octavos", "cuartos", "semis", "final")
"""Rondas eliminatorias en orden. Un torneo puede empezar en cualquiera."""

_POSICION = re.compile(r"^([12])([A-Z])$")
_TERCERO = re.compile(r"^3([A-Z]{2,})$")
_GANADOR = re.compile(r"^W(\d+)$")


@dataclass(frozen=True)
class CruceEliminatorio:
    """Un partido de la llave. `origen_*`: "1A", "2B", "3ABCDF" (tercero de esos grupos)
    o "W74" (ganador del cruce 74). `pais_sede` da la ventaja de local a un anfitrion."""

    id: int
    ronda: str
    origen_a: str
    origen_b: str
    pais_sede: str | None = None


@dataclass(frozen=True)
class DefinicionTorneo:
    """Un torneo de grupos + llave. `competicion` es su nombre en el dataset historico
    (por ejemplo "FIFA World Cup"), para cruzarlo con lo que paso (RF-014)."""

    nombre: str
    competicion: str
    fecha_inicio: date
    grupos: dict[str, tuple[Equipo, ...]]
    partidos_grupo: tuple[Partido, ...]
    criterio: CriterioClasificacion
    criterios_grupo: tuple[str, ...]
    llave: tuple[CruceEliminatorio, ...]

    def __post_init__(self) -> None:
        if not self.nombre.strip() or not self.competicion.strip():
            raise ValueError("El torneo necesita nombre y competicion.")
        self._validar_grupos()
        self._validar_llave()

    @property
    def equipos(self) -> tuple[Equipo, ...]:
        return tuple(sorted({e for g in self.grupos.values() for e in g}, key=lambda e: e.nombre))

    def grupo_de(self, equipo: Equipo) -> str:
        for letra, equipos in self.grupos.items():
            if equipo in equipos:
                return letra
        raise KeyError(equipo.nombre)

    def _validar_grupos(self) -> None:
        vistos: set[Equipo] = set()
        for letra, equipos in self.grupos.items():
            if len(equipos) < 2:
                raise ValueError(f"El grupo {letra} tiene menos de 2 equipos.")
            repetidos = vistos & set(equipos)
            if repetidos or len(set(equipos)) != len(equipos):
                raise ValueError(
                    f"Equipos repetidos entre grupos: {sorted(e.nombre for e in repetidos)}"
                )
            vistos |= set(equipos)
        for partido in self.partidos_grupo:
            grupo_local = self.grupo_de(partido.equipo_local)
            if partido.equipo_visitante not in self.grupos[grupo_local]:
                raise ValueError(
                    f"{partido.equipo_local.nombre} y {partido.equipo_visitante.nombre} "
                    "no estan en el mismo grupo."
                )
        for letra, equipos in self.grupos.items():
            esperados = len(equipos) * (len(equipos) - 1) // 2
            jugados = sum(1 for p in self.partidos_grupo if p.equipo_local in equipos)
            if jugados != esperados:
                raise ValueError(
                    f"El grupo {letra} tiene {jugados} partidos; se esperaban {esperados}."
                )
        for nombre in self.criterios_grupo:
            if nombre not in CriterioClasificacion.CRITERIOS_VALIDOS:
                raise ValueError(f"Criterio de grupo invalido: {nombre}")
        if not self.criterios_grupo or self.criterios_grupo[-1] != "sorteo":
            raise ValueError("'sorteo' tiene que ser el ultimo criterio de grupo (determinismo).")

    def _validar_llave(self) -> None:
        if not self.llave:
            raise ValueError("El torneo no tiene llave eliminatoria.")
        ids: set[int] = set()
        terceros = 0
        for cruce in self.llave:
            if cruce.ronda not in RONDAS:
                raise ValueError(f"Ronda invalida en el cruce {cruce.id}: {cruce.ronda}")
            if cruce.id in ids:
                raise ValueError(f"Cruce {cruce.id} repetido.")
            for origen in (cruce.origen_a, cruce.origen_b):
                if m := _POSICION.match(origen):
                    if m.group(2) not in self.grupos:
                        raise ValueError(f"Cruce {cruce.id}: grupo inexistente en {origen}")
                elif m := _TERCERO.match(origen):
                    terceros += 1
                    if set(m.group(1)) - self.grupos.keys():
                        raise ValueError(f"Cruce {cruce.id}: grupo inexistente en {origen}")
                elif m := _GANADOR.match(origen):
                    if int(m.group(1)) not in ids:
                        raise ValueError(
                            f"Cruce {cruce.id}: {origen} no es un cruce anterior de la llave."
                        )
                else:
                    raise ValueError(f"Cruce {cruce.id}: origen invalido '{origen}'")
            ids.add(cruce.id)
        usados = [o for c in self.llave for o in (c.origen_a, c.origen_b) if o.startswith("W")]
        if len(usados) != len(set(usados)):
            raise ValueError("Un mismo ganador alimenta dos cruces de la llave.")
        sin_destino = {c.id for c in self.llave[:-1]} - {int(o[1:]) for o in usados}
        if sin_destino:
            raise ValueError(f"Cruces cuyo ganador no sigue en la llave: {sorted(sin_destino)}")
        directos = [o for c in self.llave for o in (c.origen_a, c.origen_b) if o[0] in "12"]
        if len(directos) != len(set(directos)):
            raise ValueError("Una misma posicion de grupo se usa dos veces en la llave.")
        rondas = [c.ronda for c in self.llave]
        indices = [RONDAS.index(r) for r in rondas]
        if indices != sorted(indices) or sorted(set(indices)) != list(
            range(indices[0], len(RONDAS))
        ):
            raise ValueError(
                "Las rondas de la llave tienen que ir en orden y sin saltos hasta la final."
            )
        if terceros and any(len(e) < 3 for e in self.grupos.values()):
            raise ValueError("Con mejores terceros, todos los grupos necesitan al menos 3 equipos.")
        if terceros != self.criterio.mejores_terceros:
            raise ValueError(
                f"La llave tiene {terceros} lugares para terceros y el criterio dice "
                f"{self.criterio.mejores_terceros}."
            )
        if self.llave[-1].ronda != "final":
            raise ValueError("El ultimo cruce de la llave tiene que ser la final.")
