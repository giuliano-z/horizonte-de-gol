"""Carga del modelo entrenado (ADR-011).

Arma un predictor por nivel desde los mismos artefactos y avisa si esos
artefactos vieron datos posteriores a lo que se quiere predecir (fuga de
datos, RF-014). Lo usan la CLI (`simular`, `pipeline`, `backtest`) y la web.
"""

from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import pandas as pd

from horizonte_de_gol.aplicacion.artefactos import cargar_artefactos
from horizonte_de_gol.domain.entities import (
    ArtefactosModelo,
    ConfiguracionPipeline,
    ParametrosCapa1,
)
from horizonte_de_gol.domain.interfaces import CapaPredictiva
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos
from horizonte_de_gol.domain.pipeline.builder import PipelineBuilder
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
from horizonte_de_gol.infrastructure.persistence.dixon_coles_store import cargar_parametros_capa1
from horizonte_de_gol.infrastructure.persistence.ratings_store import cargar_datos_hasta


@dataclass(frozen=True)
class RutasModelo:
    """Donde estan la configuracion y los artefactos de un modelo."""

    config: Path
    ratings: Path
    dixon_coles: Path
    capa2: Path

    @classmethod
    def en_directorio(cls, directorio: Path, config: Path) -> "RutasModelo":
        """Artefactos con los nombres por defecto dentro de `directorio`."""
        return cls(
            config=config,
            ratings=directorio / "ratings.json",
            dixon_coles=directorio / "dixon_coles.json",
            capa2=directorio / "capa2.json",
        )


@dataclass(frozen=True)
class ModeloCargado:
    """Artefactos y un predictor por nivel pedido. Dixon-Coles siempre esta (marcadores)."""

    config: ConfiguracionPipeline
    artefactos: ArtefactosModelo
    dixon_coles: ParametrosCapa1
    predictores: dict[int, CapaPredictiva]
    ratings_hasta: date | None


def cargar_modelo(niveles: list[int], rutas: RutasModelo) -> ModeloCargado:
    """Raises:
    ArtefactoNoDisponibleError: si falta un artefacto que algun nivel necesita.
    ValueError: si un nivel no se puede armar (por ejemplo, factor sin coeficiente).
    """
    if not niveles or any(n not in (0, 1, 2) for n in niveles):
        raise ValueError(f"Los niveles tienen que ser 0, 1 o 2; recibido {niveles}.")
    base = replace(cargar_configuracion(rutas.config), nivel_maximo_capa=max(niveles))
    artefactos = cargar_artefactos(base, rutas.ratings, rutas.dixon_coles, rutas.capa2)
    dc = artefactos.capa1 or cargar_parametros_capa1(rutas.dixon_coles)
    predictores = {
        n: PipelineBuilder(replace(base, nivel_maximo_capa=n), artefactos).construir()
        for n in sorted(set(niveles))
    }
    return ModeloCargado(
        config=base,
        artefactos=artefactos,
        dixon_coles=dc,
        predictores=predictores,
        ratings_hasta=cargar_datos_hasta(rutas.ratings),
    )


def avisos_de_fuga(modelo: ModeloCargado, desde: date) -> list[str]:
    """Avisos si algun artefacto se entreno con datos de `desde` en adelante.

    Se devuelven para que cada composition root los muestre e incluya en sus reportes.
    """
    fechas: list[tuple[str, date | None]] = [
        ("Elo", modelo.ratings_hasta),
        ("Dixon-Coles", modelo.dixon_coles.fecha_referencia),
    ]
    if modelo.artefactos.capa2 is not None:
        fechas.append(("Capa 2", modelo.artefactos.capa2.fecha_corte))
    avisos = []
    for nombre, fecha in fechas:
        if fecha is None:
            avisos.append(
                f"{nombre}: el artefacto no dice hasta que fecha se entreno (regeneralo para "
                "poder chequear fuga de datos)."
            )
        elif fecha > desde:
            avisos.append(
                f"{nombre} se entreno con datos hasta {fecha.isoformat()}, despues de "
                f"{desde.isoformat()}. No es una prediccion previa honesta."
            )
    return avisos


def historial_antes_de(
    jugados: pd.DataFrame, fecha: date, modelo: ModeloCargado
) -> HistorialPartidos:
    """Historial de Capa 2 con solo los partidos anteriores a `fecha`."""
    previos = jugados[jugados["fecha"] < fecha].reset_index(drop=True)
    return HistorialPartidos(previos, modelo.config.capa2)
