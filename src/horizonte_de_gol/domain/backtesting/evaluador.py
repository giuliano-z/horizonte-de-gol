"""Evaluador de backtesting por capas. RF-014.

Reutiliza PipelineBuilder variando ConfiguracionPipeline.nivel_maximo_capa
para las 4 configuraciones de RF-014 (0 / 0+1 / 0+1+2 / 0+1+2+3).

TODO (F3, deuda explicitada en ADR-002): definir si "0+1+2+3" en este modo
corre Monte Carlo por partido del test set o solo evalua P_final - decision
diferida sin bloquear la arquitectura (Axioma 3).
"""

import pandas as pd

from horizonte_de_gol.domain.entities import ConfiguracionPipeline


def evaluar(test_set: pd.DataFrame, config: ConfiguracionPipeline) -> dict[str, float]:
    """TODO RF-014.

    Para cada partido del test_set: predecir con
    PipelineBuilder(config, artefactos).construir(), comparar contra el resultado real,
    y devolver accuracy/Brier/Log-Loss (ver metricas.py). Advertir si hay
    overlap temporal con el dataset de entrenamiento (RF-014, RNF-009).
    """
    raise NotImplementedError
