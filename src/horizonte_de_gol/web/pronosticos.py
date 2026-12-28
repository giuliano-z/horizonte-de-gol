"""Pagina de pronosticos: ultima copia valida del registro y que mostrar de ella (RF-025)."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from horizonte_de_gol.domain.pronosticos.calendario import DIAS_DE_ANTICIPACION
from horizonte_de_gol.domain.pronosticos.puntaje import HORA_ARGENTINA, Estado
from horizonte_de_gol.infrastructure.persistence.historial_remoto import HistorialNoDisponibleError
from horizonte_de_gol.infrastructure.persistence.historial_store import (
    HistorialH,
    ResumenH,
    TandaH,
)

logger = logging.getLogger("horizonte_de_gol.web.pronosticos")

SEGUNDOS_ENTRE_LECTURAS = 30 * 60
MINIMO_PARA_CONCLUIR = 100
"""R14: con menos partidos puntuados, la pagina avisa que son pocos."""

ETIQUETA_ESTADO: dict[Estado, str] = {
    Estado.PENDIENTE: "Pendiente",
    Estado.SIN_RESULTADO: "Sin resultado",
    Estado.FUERA_DE_TERMINO: "Fuera de término",
    Estado.EXCLUIDO: "Excluido",
    Estado.NO_PUBLICADO: "No publicado",
}


@dataclass(frozen=True)
class TandaVista:
    torneo: str
    tanda: TandaH

    se_publica: date
    """Hoy, si la corrida viene atrasada."""

    @property
    def puntuados(self) -> int:
        return sum(p.estado is Estado.PUNTUADO for p in self.tanda.partidos)

    @property
    def aciertos(self) -> int:
        return sum(p.acierto is True for p in self.tanda.partidos)


@dataclass(frozen=True)
class VistaPronosticos:
    resumen: ResumenH | None
    proximas: tuple[TandaVista, ...]
    """Las publicadas que no pasaron y la primera por publicar, si hay."""
    anteriores: tuple[TandaVista, ...]
    """La mas nueva primero. Incluye las que no se publicaron (N9)."""
    sin_resultado: int
    leido: datetime
    """Cuando se bajo esta copia, en hora argentina."""
    desactualizada: bool
    """La ultima lectura fallo: se muestra la copia anterior (N10)."""


class LectorHistorial:
    """Guarda en memoria la ultima copia valida. Ningun visitante dispara una descarga."""

    def __init__(self, descargar: Callable[[], HistorialH], reloj: Callable[[], datetime]) -> None:
        self._descargar = descargar
        self._reloj = reloj
        self._copia: tuple[HistorialH, datetime] | None = None
        self._fallo = False

    def actualizar(self) -> None:
        self._fallo = True  # hasta que la lectura termine bien
        try:
            historial = self._descargar()
        except HistorialNoDisponibleError as e:
            logger.warning("no se actualiza el historial: %s", e)
        else:
            self._copia = (historial, self._reloj())
            self._fallo = False

    async def mantener_al_dia(self) -> None:
        while True:
            try:
                await asyncio.to_thread(self.actualizar)
            except Exception:
                # Un error no previsto no puede dejar la pagina sin actualizar para siempre.
                logger.exception("error inesperado al leer el historial")
            await asyncio.sleep(SEGUNDOS_ENTRE_LECTURAS)

    def vista(self) -> VistaPronosticos | None:
        """Lo que muestra la pagina, o None si nunca se pudo leer el registro."""
        if self._copia is None:
            return None
        historial, leido = self._copia
        hoy = self._reloj().astimezone(HORA_ARGENTINA).date()
        tandas = sorted(
            (
                TandaVista(t.nombre, x, max(hoy, x.fecha - timedelta(days=DIAS_DE_ANTICIPACION)))
                for t in historial.torneos
                for x in t.tandas
            ),
            key=lambda v: v.tanda.fecha,
        )
        futuras = [v for v in tandas if v.tanda.fecha >= hoy]
        proximas = [v for v in futuras if v.tanda.estado == "publicada"]
        proximas += [v for v in futuras if v.tanda.estado == "por_publicar"][:1]
        anteriores = [v for v in tandas if v.tanda.fecha < hoy and v.tanda.estado != "por_publicar"]
        return VistaPronosticos(
            resumen=historial.resumen,
            proximas=tuple(proximas),
            anteriores=tuple(reversed(anteriores)),
            sin_resultado=sum(
                p.estado is Estado.SIN_RESULTADO for v in tandas for p in v.tanda.partidos
            ),
            leido=leido.astimezone(HORA_ARGENTINA),
            desactualizada=self._fallo,
        )


def ahora_utc() -> datetime:
    return datetime.now(UTC)
