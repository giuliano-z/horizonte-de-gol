"""Casos de uso de torneo: preparar, simular un nivel y reconstruir lo que paso (ADR-009/010)."""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from horizonte_de_gol.aplicacion.errores import ErrorDeAplicacion
from horizonte_de_gol.aplicacion.modelo import (
    ModeloCargado,
    RutasModelo,
    avisos_de_fuga,
    cargar_modelo,
    historial_antes_de,
)
from horizonte_de_gol.aplicacion.partidos import partidos_desde_df
from horizonte_de_gol.domain.backtesting.torneo import RecorridoReal, recorrido_real
from horizonte_de_gol.domain.entities import DefinicionTorneo, ResultadoTorneo
from horizonte_de_gol.domain.layers.capa3_montecarlo.simulador import SimuladorTorneo
from horizonte_de_gol.infrastructure.data_loaders.fixture import (
    TorneoInvalidoError,
    cargar_torneo,
)
from horizonte_de_gol.infrastructure.data_loaders.historico import (
    cargar_definiciones_por_penales,
)
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError


@dataclass(frozen=True)
class TorneoPreparado:
    """Torneo y modelo listos para simular.

    `avisos` (fuga de datos) van en los reportes; `notas` (equipos sin historial,
    sedes que no juegan) son informativas.
    """

    definicion: DefinicionTorneo
    modelo: ModeloCargado
    avisos: list[str]
    notas: list[str]


def preparar_torneo(definicion: Path, niveles: list[int], rutas: RutasModelo) -> TorneoPreparado:
    """Raises ErrorDeAplicacion si el torneo es invalido o falta un artefacto."""
    try:
        torneo_def = cargar_torneo(definicion)
    except TorneoInvalidoError as e:
        raise ErrorDeAplicacion(str(e)) from e
    try:
        modelo = cargar_modelo(niveles, rutas)
    except (ArtefactoNoDisponibleError, ValueError) as e:
        raise ErrorDeAplicacion(str(e)) from e
    notas = []
    desconocidos = [e.nombre for e in torneo_def.equipos if not modelo.dixon_coles.conoce(e)]
    if desconocidos:
        notas.append(
            "sin historial en Dixon-Coles (parametros por defecto, baja confianza): "
            + ", ".join(desconocidos)
        )
    nombres = {e.nombre for e in torneo_def.equipos}
    sedes = sorted({c.pais_sede for c in torneo_def.llave if c.pais_sede} - nombres)
    if sedes:
        notas.append(
            "estos paises sede no juegan el torneo, sus cruces son neutrales: " + ", ".join(sedes)
        )
    return TorneoPreparado(
        definicion=torneo_def,
        modelo=modelo,
        avisos=avisos_de_fuga(modelo, torneo_def.fecha_inicio),
        notas=notas,
    )


def simular_nivel(
    torneo_def: DefinicionTorneo,
    modelo: ModeloCargado,
    nivel: int,
    jugados: pd.DataFrame,
    n: int,
    seed: int,
) -> ResultadoTorneo:
    """Monte Carlo con el historial cortado en el inicio del torneo (ADR-009).

    Raises ErrorDeAplicacion si el simulador rechaza la combinacion (ej. criterio no soportado).
    """
    historial = historial_antes_de(jugados, torneo_def.fecha_inicio, modelo)
    try:
        simulador = SimuladorTorneo(
            torneo_def, modelo.predictores[nivel], modelo.dixon_coles, historial.contexto
        )
        return simulador.simular(n, seed)
    except ValueError as e:
        raise ErrorDeAplicacion(str(e)) from e


def recorrido_real_del_dataset(
    torneo_def: DefinicionTorneo, jugados: pd.DataFrame, penales: Path
) -> RecorridoReal:
    """La llave real del torneo segun el dataset (ADR-010).

    Raises ErrorDeAplicacion si los partidos no encajan con la llave del YAML.
    """
    if not penales.exists():
        raise ErrorDeAplicacion(f"no existe el archivo de penales '{penales}'.")
    fin_grupos = max(p.fecha for p in torneo_def.partidos_grupo)
    nombres = {e.nombre for e in torneo_def.equipos}
    llave_df = jugados[
        (jugados["torneo"] == torneo_def.competicion)
        & (jugados["fecha"] > fin_grupos)
        & jugados["equipo_local"].isin(nombres)
        & jugados["equipo_visitante"].isin(nombres)
    ]
    try:
        return recorrido_real(
            torneo_def, partidos_desde_df(llave_df), cargar_definiciones_por_penales(penales)
        )
    except ValueError as e:
        raise ErrorDeAplicacion(f"No se pudo reconstruir el torneo real: {e}") from e
