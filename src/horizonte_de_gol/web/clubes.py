"""Modelo de clubes de la web: partidos destacados, ranking y aciertos (RF-020/021, ADR-013).

Es el mismo motor que el de selecciones, entrenado aparte con la Liga Profesional
argentina. Se calcula todo una vez al arrancar, como el resto de la web (ADR-011).
"""

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from horizonte_de_gol.aplicacion.modelo import ModeloCargado, RutasModelo, cargar_modelo
from horizonte_de_gol.domain.backtesting.evaluador import ReporteBacktest
from horizonte_de_gol.domain.entities import Equipo
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import wdl_tiempo_extra
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos
from horizonte_de_gol.domain.layers.capa3_montecarlo.eliminacion import (
    FRACCION_ALARGUE,
    probabilidades_eliminacion,
)
from horizonte_de_gol.domain.layers.capa3_montecarlo.tanda import (
    conversion_suavizada,
    prob_gana_tanda,
)
from horizonte_de_gol.infrastructure.data_loaders.destacados import (
    PartidoDestacado,
    Pateador,
    cargar_destacados,
)
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.web.configuracion import ConfiguracionWeb
from horizonte_de_gol.web.snapshot import (
    NIVELES,
    FilaRanking,
    HistorialAciertos,
    VistaPartido,
    contexto_ab,
    historial_aciertos,
    ranking_elo,
    vista_partido,
)

NIVEL_FINAL_CLUBES = 1
"""ADR-013: en clubes la Capa 2 no mejora fuera de muestra; manda Elo + Dixon-Coles."""

DIAS_ACTIVO = 365
"""Un club entra al ranking si jugo en el ultimo anio (los descendidos salen solos)."""

N_PREVIOS = 6
FUENTE_CLUBES = "football-data.co.uk (Liga Profesional argentina)"
URL_FUENTE_CLUBES = "https://www.football-data.co.uk/argentina.php"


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
class VistaDestacado:
    destacado: PartidoDestacado
    vista: VistaPartido
    eliminacion: EliminacionAB | None
    previos: tuple[EnfrentamientoPrevio, ...]
    puesto_a: int | None
    puesto_b: int | None
    tanda: VistaTanda | None = None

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


@dataclass(frozen=True)
class SnapshotClubes:
    datos_hasta: date
    nivel_final: int
    ranking: tuple[FilaRanking, ...]
    backtest: ReporteBacktest
    temporada: HistorialAciertos
    destacados: tuple[VistaDestacado, ...]

    def destacado(self, slug: str) -> VistaDestacado | None:
        return next((d for d in self.destacados if d.destacado.slug == slug), None)

    @property
    def proximo(self) -> VistaDestacado | None:
        """El primer destacado que todavia no se jugo segun los datos del modelo."""
        return next((d for d in self.destacados if d.destacado.fecha >= self.datos_hasta), None)


def _eliminacion(
    modelo: ModeloCargado, historial: HistorialPartidos, fecha: date, a: str, b: str, sede: str
) -> EliminacionAB:
    contexto, invertido = contexto_ab(historial, fecha, a, b, sede)
    noventa = modelo.predictores[NIVEL_FINAL_CLUBES].predecir(contexto)
    alargue = wdl_tiempo_extra(modelo.dixon_coles, contexto, FRACCION_ALARGUE)
    p = probabilidades_eliminacion(noventa, alargue)
    if invertido:
        return EliminacionAB(
            a_90=p.visitante_90,
            b_90=p.local_90,
            a_alargue=p.visitante_alargue,
            b_alargue=p.local_alargue,
            penales=p.penales,
            alargue=p.alargue,
            pasa_a=p.pasa_visitante,
            pasa_b=p.pasa_local,
        )
    return EliminacionAB(
        a_90=p.local_90,
        b_90=p.visitante_90,
        a_alargue=p.local_alargue,
        b_alargue=p.visitante_alargue,
        penales=p.penales,
        alargue=p.alargue,
        pasa_a=p.pasa_local,
        pasa_b=p.pasa_visitante,
    )


def _tanda(d: PartidoDestacado, e: EliminacionAB) -> VistaTanda:
    if d.penales is None:
        raise ValueError(f"el destacado '{d.slug}' no tiene pateadores")

    def vista(lado: tuple[Pateador, ...]) -> tuple[PateadorVista, ...]:
        return tuple(
            PateadorVista(
                p.nombre, p.convertidos, p.pateados, conversion_suavizada(p.convertidos, p.pateados)
            )
            for p in lado
        )

    a, b = vista(d.penales.local), vista(d.penales.visitante)
    gana_a = prob_gana_tanda([p.conversion for p in a], [p.conversion for p in b])
    campeon_a = e.a_90 + e.a_alargue + e.penales * gana_a
    return VistaTanda(
        a=a,
        b=b,
        gana_a=gana_a,
        campeon_a=campeon_a,
        campeon_b=1.0 - campeon_a,
        fuente=d.penales.fuente,
        nota=d.penales.nota,
    )


def _previos(jugados: pd.DataFrame, a: str, b: str) -> tuple[EnfrentamientoPrevio, ...]:
    cruces = jugados[
        ((jugados["equipo_local"] == a) & (jugados["equipo_visitante"] == b))
        | ((jugados["equipo_local"] == b) & (jugados["equipo_visitante"] == a))
    ].tail(N_PREVIOS)
    previos = []
    for fila in cruces.iloc[::-1].to_dict("records"):
        previos.append(
            EnfrentamientoPrevio(
                fecha=fila["fecha"],
                torneo=str(fila["torneo"]),
                local=str(fila["equipo_local"]),
                visitante=str(fila["equipo_visitante"]),
                goles_local=int(fila["goles_local"]),
                goles_visitante=int(fila["goles_visitante"]),
            )
        )
    return tuple(previos)


def construir_clubes(config: ConfiguracionWeb) -> SnapshotClubes:
    """Carga el modelo de clubes (actual y retro) y precalcula ranking, aciertos y destacados.

    Raises:
        ErrorDeAplicacion: si falta un artefacto.
        DestacadosInvalidosError: si el archivo de destacados no es valido.
        ValueError: si el dataset falta, los artefactos no dicen su corte o un destacado
            nombra un club que el modelo no conoce.
    """
    if not config.dataset_clubes.exists():
        raise ValueError(f"no existe el dataset de clubes '{config.dataset_clubes}'")
    jugados = cargar_partidos_jugados(config.dataset_clubes)
    niveles = list(NIVELES)
    actual = cargar_modelo(
        niveles, RutasModelo.en_directorio(config.artefactos_clubes, config.config_clubes)
    )
    retro = cargar_modelo(
        niveles, RutasModelo.en_directorio(config.artefactos_clubes_retro, config.config_clubes)
    )
    if actual.ratings_hasta is None or retro.ratings_hasta is None:
        raise ValueError("los ratings de clubes no dicen hasta que fecha se entrenaron")
    if retro.ratings_hasta >= actual.ratings_hasta:
        raise ValueError("el modelo retro de clubes tiene que cortar antes que el actual")
    backtest, temporada = historial_aciertos(
        retro, jugados, retro.ratings_hasta, NIVEL_FINAL_CLUBES
    )

    desde = actual.ratings_hasta - timedelta(days=DIAS_ACTIVO)
    recientes = jugados[jugados["fecha"] >= desde]
    activos = frozenset(recientes["equipo_local"]) | frozenset(recientes["equipo_visitante"])
    conocidos = {e.nombre for e in actual.artefactos.capa0.ratings}
    ranking = ranking_elo(actual, activos & conocidos)
    puestos = {f.equipo: f.posicion for f in ranking}

    historial = HistorialPartidos(jugados, actual.config.capa2)
    vistas = []
    for d in cargar_destacados(config.destacados):
        desconocidos = [
            e for e in (d.local, d.visitante) if Equipo(e) not in actual.artefactos.capa0.ratings
        ]
        if desconocidos:
            raise ValueError(f"el destacado '{d.slug}' nombra clubes sin rating: {desconocidos}")
        sede = "neutral" if d.sede == "neutral" else "a"
        eliminacion = (
            _eliminacion(actual, historial, actual.ratings_hasta, d.local, d.visitante, sede)
            if d.eliminacion
            else None
        )
        if d.penales is not None and eliminacion is None:
            raise ValueError(f"el destacado '{d.slug}' tiene pateadores pero no es de eliminacion")
        vistas.append(
            VistaDestacado(
                destacado=d,
                vista=vista_partido(
                    actual,
                    historial,
                    actual.ratings_hasta,
                    d.local,
                    d.visitante,
                    sede,
                    NIVEL_FINAL_CLUBES,
                ),
                eliminacion=eliminacion,
                previos=_previos(jugados, d.local, d.visitante),
                puesto_a=puestos.get(d.local),
                puesto_b=puestos.get(d.visitante),
                tanda=_tanda(d, eliminacion) if d.penales is not None and eliminacion else None,
            )
        )
    return SnapshotClubes(
        datos_hasta=actual.ratings_hasta,
        nivel_final=NIVEL_FINAL_CLUBES,
        ranking=ranking,
        backtest=backtest,
        temporada=temporada,
        destacados=tuple(vistas),
    )
