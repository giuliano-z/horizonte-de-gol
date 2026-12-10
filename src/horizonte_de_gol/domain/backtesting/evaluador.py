"""Backtesting de partidos por nivel de capas (RF-014, ADR-010).

Cada nivel (0, 0+1, 0+1+2) predice el MISMO conjunto de partidos, asi los
reportes son comparables por construccion. El nivel 0+1+2+3 no cambia la
prediccion de un partido: se evalua a nivel torneo en `backtesting.torneo`.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from horizonte_de_gol.domain.backtesting.metricas import (
    RESULTADOS,
    accuracy,
    brier_score,
    log_loss,
)
from horizonte_de_gol.domain.entities import ContextoPrediccion, Partido, PrediccionWDL
from horizonte_de_gol.domain.interfaces import CapaPredictiva

ETIQUETA_UNIFORME = "uniforme"
"""Referencia sin modelo: 1/3 a cada resultado (log-loss = ln 3 ≈ 1,099)."""

_UNIFORME = PrediccionWDL(p_w=1 / 3, p_d=1 / 3, p_l=1 / 3)


@dataclass(frozen=True)
class MetricasModelo:
    """`accuracy` es None para la referencia uniforme: sin resultado mas probable, no aplica."""

    etiqueta: str
    accuracy: float | None
    brier: float
    log_loss: float


@dataclass(frozen=True)
class ReporteBacktest:
    """Metricas de cada modelo sobre los mismos `n_partidos`."""

    n_partidos: int
    frecuencia_real: Mapping[str, float]
    modelos: tuple[MetricasModelo, ...]

    def de(self, etiqueta: str) -> MetricasModelo:
        for modelo in self.modelos:
            if modelo.etiqueta == etiqueta:
                return modelo
        raise KeyError(etiqueta)


def resultado_real(partido: Partido) -> str:
    """W, D o L desde el punto de vista del local.

    Raises:
        ValueError: si el partido no tiene resultado.
    """
    if partido.goles_local is None or partido.goles_visitante is None:
        raise ValueError(
            f"{partido.equipo_local.nombre} vs {partido.equipo_visitante.nombre} "
            f"({partido.fecha}) no tiene resultado: no se puede evaluar."
        )
    if partido.goles_local > partido.goles_visitante:
        return "W"
    return "D" if partido.goles_local == partido.goles_visitante else "L"


def evaluar(
    partidos: Sequence[Partido],
    predictores: Mapping[str, CapaPredictiva],
    contexto: Callable[[Partido], ContextoPrediccion],
) -> ReporteBacktest:
    """Predice cada partido con cada predictor y calcula accuracy, Brier y log-loss.

    `contexto` arma el historial de cada partido; tiene que mirar solo partidos
    anteriores a su fecha (HistorialPartidos lo garantiza).

    Raises:
        ValueError: sin partidos, sin predictores, o con un partido sin resultado.
    """
    if not partidos:
        raise ValueError("El test set esta vacio.")
    if not predictores:
        raise ValueError("No hay modelos para evaluar.")
    if ETIQUETA_UNIFORME in predictores:
        raise ValueError(f"'{ETIQUETA_UNIFORME}' es la etiqueta reservada de la referencia.")
    reales = [resultado_real(p) for p in partidos]
    contextos = [contexto(p) for p in partidos]

    def metricas(etiqueta: str, predicciones: list[PrediccionWDL]) -> MetricasModelo:
        return MetricasModelo(
            etiqueta=etiqueta,
            accuracy=accuracy(predicciones, reales),
            brier=brier_score(predicciones, reales),
            log_loss=log_loss(predicciones, reales),
        )

    uniforme = metricas(ETIQUETA_UNIFORME, [_UNIFORME] * len(partidos))
    modelos = [replace(uniforme, accuracy=None)]
    for etiqueta, predictor in predictores.items():
        modelos.append(metricas(etiqueta, [predictor.predecir(c) for c in contextos]))
    return ReporteBacktest(
        n_partidos=len(partidos),
        frecuencia_real={r: reales.count(r) / len(reales) for r in RESULTADOS},
        modelos=tuple(modelos),
    )
