"""Lo que muestra la pagina de un destacado, calculado al arrancar o congelado (RF-020, RF-025)."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from pydantic import ConfigDict, TypeAdapter, ValidationError

from horizonte_de_gol.infrastructure.data_loaders.destacados import PartidoDestacado
from horizonte_de_gol.web.snapshot import HistorialAciertos, VistaPartido

HORA_ARGENTINA = timezone(timedelta(hours=-3))


class CongeladoInvalidoError(ValueError):
    """Un pronostico congelado falta, no respeta el esquema o es de otro partido."""


@dataclass(frozen=True)
class EliminacionAB:
    """RF-020: como se define un partido que no puede terminar empatado, desde A."""

    a_90: float
    b_90: float
    a_alargue: float
    b_alargue: float
    penales: float
    alargue: float
    pasa_a: float
    pasa_b: float


@dataclass(frozen=True)
class EnfrentamientoPrevio:
    fecha: date
    torneo: str
    local: str
    visitante: str
    goles_local: int
    goles_visitante: int


@dataclass(frozen=True)
class PateadorVista:
    nombre: str
    convertidos: int
    pateados: int
    conversion: float


@dataclass(frozen=True)
class VistaTanda:
    """Tanda por pateador (RF-022): reemplaza la moneda de los penales para el campeon."""

    a: tuple[PateadorVista, ...]
    b: tuple[PateadorVista, ...]
    gana_a: float
    campeon_a: float
    campeon_b: float
    fuente: str
    nota: str | None = None


@dataclass(frozen=True)
class PronosticoCongelado:
    """R17: todo lo que publico la web antes de un partido, con la version que lo calculo."""

    __pydantic_config__ = ConfigDict(extra="forbid")

    version: str
    publicado: datetime
    pr: str
    nota: str | None
    fuente_datos: str
    url_fuente_datos: str
    vista: VistaPartido
    eliminacion: EliminacionAB | None
    previos: tuple[EnfrentamientoPrevio, ...]
    puesto_a: int | None
    puesto_b: int | None
    tanda: VistaTanda | None
    temporada: HistorialAciertos


@dataclass(frozen=True)
class VistaDestacado:
    destacado: PartidoDestacado
    vista: VistaPartido
    eliminacion: EliminacionAB | None
    previos: tuple[EnfrentamientoPrevio, ...]
    puesto_a: int | None
    puesto_b: int | None
    tanda: VistaTanda | None = None
    congelado: PronosticoCongelado | None = None

    @property
    def campeon_a(self) -> float | None:
        """Probabilidad de campeon de A: con la tanda por pateador si la hay (RF-022)."""
        if self.tanda is not None:
            return self.tanda.campeon_a
        return self.eliminacion.pasa_a if self.eliminacion is not None else None

    @property
    def campeon_b(self) -> float | None:
        if self.tanda is not None:
            return self.tanda.campeon_b
        return self.eliminacion.pasa_b if self.eliminacion is not None else None

    @property
    def acierto_90(self) -> bool | None:
        """Si paso el resultado mas probable a los 90 minutos; None si no se jugo."""
        r = self.destacado.resultado
        if r is None:
            return None
        p = self.vista.final
        # A igualdad de probabilidades vale el orden local, empate, visitante (R8).
        opciones = ((p.gana_a, 1), (p.empate, 0), (p.gana_b, -1))
        elegido = max(opciones, key=lambda o: o[0])[1]
        diferencia = r.goles_local - r.goles_visitante
        return elegido == (diferencia > 0) - (diferencia < 0)

    @property
    def acierto_campeon(self) -> bool | None:
        """Si salio campeon el favorito; None si no se jugo o no es de eliminacion."""
        r = self.destacado.resultado
        if r is None or r.gana is None or self.campeon_a is None or self.campeon_b is None:
            return None
        return (self.campeon_a >= self.campeon_b) == (r.gana == "local")


def _inicio(destacado: PartidoDestacado) -> datetime:
    """Hora de comienzo; sin hora vale el primer minuto del dia (N3)."""
    hora = time.fromisoformat(destacado.hora) if destacado.hora else time()
    return datetime.combine(destacado.fecha, hora, HORA_ARGENTINA)


def cargar_congelado(carpeta: Path, destacado: PartidoDestacado) -> VistaDestacado | None:
    """La vista congelada de `destacado`, o None si no tiene archivo en `carpeta`.

    Se lee aca y no en `infrastructure/` porque el archivo guarda vistas de la web, y la
    infraestructura no puede depender de ellas.

    Raises:
        CongeladoInvalidoError: si ya se jugo y falta, el archivo no respeta el esquema, es
            de otro partido o no se publico antes de que empezara.
    """
    ruta = carpeta / f"{destacado.slug}.json"
    if not ruta.exists():
        if destacado.resultado is not None:
            raise CongeladoInvalidoError(
                f"el destacado '{destacado.slug}' ya se jugo y no tiene pronostico en '{ruta}'"
            )
        return None
    try:
        c = TypeAdapter(PronosticoCongelado).validate_json(ruta.read_bytes())
    except ValidationError as e:
        raise CongeladoInvalidoError(f"'{ruta}' no respeta el esquema: {e}") from None
    sede = "neutral" if destacado.sede == "neutral" else "a"
    if (c.vista.a, c.vista.b, c.vista.sede) != (destacado.local, destacado.visitante, sede):
        raise CongeladoInvalidoError(f"'{ruta}' es de otro partido: {c.vista.a} vs {c.vista.b}")
    if c.publicado.tzinfo is None or c.publicado >= _inicio(destacado):
        raise CongeladoInvalidoError(f"'{ruta}' no se publico antes del partido")
    return VistaDestacado(
        destacado=destacado,
        vista=c.vista,
        eliminacion=c.eliminacion,
        previos=c.previos,
        puesto_a=c.puesto_a,
        puesto_b=c.puesto_b,
        tanda=c.tanda,
        congelado=c,
    )
