"""Calibracion de los coeficientes de Capa 2. RF-005/006/007/009, ADR-008.

Los coeficientes se eligen fuera de muestra: sobre los partidos de una
ventana previa a la fecha de corte, cada uno predicho con una base Dixon-Coles
estimada SOLO con datos anteriores a su bloque, se minimiza el log-loss de la
prediccion integrada. Si un factor no aporta sobre la base, su coeficiente
queda cerca de 0: el dato dice si el factor sirve.
"""

from datetime import date, timedelta

import numpy as np
import numpy.typing as npt
import pandas as pd
from scipy.optimize import minimize

from horizonte_de_gol.domain.entities import (
    ConfiguracionPipeline,
    DiagnosticoCapa2,
    Equipo,
    ParametrosCapa2,
    Partido,
    TipoSede,
)
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.domain.layers.capa1_dixon_coles.estimador import EstimadorDixonColes
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import Capa1Predictor
from horizonte_de_gol.domain.layers.capa2_factores import registry
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos

COTA_COEFICIENTE = 3.0
"""|c| > 3 moveria el logit 6 puntos por un solo factor: seria un bug, no futbol."""

Array = npt.NDArray[np.float64]


def _resultado(goles_local: int, goles_visitante: int) -> int:
    """0 = gana local, 1 = empate, 2 = gana visitante."""
    if goles_local > goles_visitante:
        return 0
    if goles_local == goles_visitante:
        return 1
    return 2


def log_loss_y_gradiente(
    coeficientes: Array, logits_base: Array, valores: Array, resultados: npt.NDArray[np.int64]
) -> tuple[float, Array]:
    """Log-loss promedio de la prediccion integrada y su gradiente en los coeficientes.

    logits_base: (n, 2) con log(P(G)/P(E)) y log(P(P)/P(E)).
    valores: (n, k) con el valor de cada factor. resultados: (n,) en {0, 1, 2}.
    """
    desplazamiento = valores @ coeficientes
    z = np.column_stack(
        [
            logits_base[:, 0] + desplazamiento,
            np.zeros(len(resultados)),
            logits_base[:, 1] - desplazamiento,
        ]
    )
    z -= z.max(axis=1, keepdims=True)
    log_p = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
    p = np.exp(log_p)
    n = len(resultados)
    perdida = -float(log_p[np.arange(n), resultados].mean())
    observado = np.zeros_like(p)
    observado[np.arange(n), resultados] = 1.0
    residuo = (p[:, 0] - observado[:, 0]) - (p[:, 2] - observado[:, 2])
    gradiente = (valores * residuo[:, None]).mean(axis=0)
    return perdida, gradiente


def calibrar_coeficientes(
    jugados: pd.DataFrame, config: ConfiguracionPipeline, fecha_corte: date
) -> tuple[ParametrosCapa2, DiagnosticoCapa2]:
    """Calibra un coeficiente por factor activo con partidos previos a `fecha_corte`.

    Raises:
        ValueError: sin factores activos, factor no registrado o ventana vacia.
        RuntimeError: si el optimizador no converge.
    """
    activos = sorted(config.capa2.factores_activos)
    if not activos:
        raise ValueError("No hay factores de Capa 2 activos para calibrar.")
    fabricas = registry.factores_disponibles()
    desconocidos = set(activos) - fabricas.keys()
    if desconocidos:
        raise ValueError(f"Factores de Capa 2 no registrados: {sorted(desconocidos)}")
    factores = [fabricas[nombre](config.capa2, 1.0) for nombre in activos]

    previos = jugados[jugados["fecha"] < fecha_corte]
    inicio = fecha_corte - timedelta(days=config.capa2.ventana_calibracion_dias)
    ventana = previos[previos["fecha"] >= inicio]
    if ventana.empty:
        raise ValueError(
            f"No hay partidos entre {inicio.isoformat()} y {fecha_corte.isoformat()} "
            "para calibrar la Capa 2."
        )
    historial = HistorialPartidos(previos, config.capa2)

    logits: list[tuple[float, float]] = []
    valores: list[list[float]] = []
    resultados: list[int] = []
    n_refits = 0
    bloque = timedelta(days=config.capa2.bloque_refit_dias)
    desde = inicio
    while desde < fecha_corte:
        hasta = min(desde + bloque, fecha_corte)
        partidos_bloque = ventana[(ventana["fecha"] >= desde) & (ventana["fecha"] < hasta)]
        if not partidos_bloque.empty:
            base = _base_al(previos, config, desde)
            n_refits += 1
            for fecha, local, visitante, gl, gv, sede in partidos_bloque[
                [
                    "fecha",
                    "equipo_local",
                    "equipo_visitante",
                    "goles_local",
                    "goles_visitante",
                    "tipo_sede",
                ]
            ].itertuples(index=False, name=None):
                partido = Partido(Equipo(str(local)), Equipo(str(visitante)), fecha, TipoSede(sede))
                contexto = historial.contexto(partido)
                pred = base.predecir(contexto)
                logits.append((np.log(pred.p_w / pred.p_d), np.log(pred.p_l / pred.p_d)))
                valores.append([_valor_o_cero(f.valor(contexto)) for f in factores])
                resultados.append(_resultado(int(gl), int(gv)))
        desde = hasta

    logits_base = np.asarray(logits, dtype=np.float64)
    matriz_valores = np.asarray(valores, dtype=np.float64)
    y = np.asarray(resultados, dtype=np.int64)
    k = len(activos)

    resultado = minimize(
        log_loss_y_gradiente,
        np.zeros(k),
        args=(logits_base, matriz_valores, y),
        jac=True,
        method="L-BFGS-B",
        bounds=[(-COTA_COEFICIENTE, COTA_COEFICIENTE)] * k,
    )
    if not resultado.success:
        raise RuntimeError(f"La calibracion de Capa 2 no convergio: {resultado.message}")
    coeficientes = {nombre: float(c) for nombre, c in zip(activos, resultado.x, strict=True)}
    pegados = [n for n, c in coeficientes.items() if abs(c) >= COTA_COEFICIENTE - 1e-6]
    if pegados:
        raise RuntimeError(
            f"Coeficientes en la cota +-{COTA_COEFICIENTE}: {pegados}. "
            "Revisar el factor o los datos."
        )
    log_loss_base = log_loss_y_gradiente(np.zeros(k), logits_base, matriz_valores, y)[0]
    return (
        ParametrosCapa2(coeficientes=coeficientes, fecha_corte=fecha_corte),
        DiagnosticoCapa2(
            log_loss_base=log_loss_base,
            log_loss_final=float(resultado.fun),
            n_partidos=len(y),
            n_refits_base=n_refits,
            fecha_inicio=inicio,
            fecha_corte=fecha_corte,
        ),
    )


def _valor_o_cero(valor: float | None) -> float:
    return 0.0 if valor is None else valor


def _base_al(previos: pd.DataFrame, config: ConfiguracionPipeline, fecha: date) -> Capa1Predictor:
    """Capa 1 estimada solo con partidos anteriores a `fecha` (sin fuga de datos)."""
    anteriores = previos[previos["fecha"] < fecha]
    ratings = EstimadorElo(config.capa0).estimar(anteriores)
    parametros, _ = EstimadorDixonColes(
        config.capa1, ratings, config.capa0.rating_inicial, fecha
    ).estimar(anteriores)
    return Capa1Predictor(parametros)
