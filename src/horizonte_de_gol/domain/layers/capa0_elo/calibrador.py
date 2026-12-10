"""Calibracion rolling del parametro d (propension al empate). RF-002.

Rolling: cada partido del training se evalua con los ratings VIGENTES ANTES de
jugarse, no con los finales (que ya "conocen" ese resultado). La reconstruccion
usa la misma regla de actualizacion que EstimadorElo (recorrer_historico).

Dominio puro (ADR-006): recibe el historico ya cargado y devuelve un
ResultadoCalibracionD. Persistir d es trabajo de infraestructura.
"""

from dataclasses import dataclass
from datetime import date

import numpy as np
import numpy.typing as npt
import pandas as pd
from scipy.optimize import minimize_scalar

from horizonte_de_gol.domain.entities import ConfiguracionCapa0, Equipo, ResultadoCalibracionD
from horizonte_de_gol.domain.entities.parametros import D_MAXIMO_ESPERADO, D_MINIMO_ESPERADO
from horizonte_de_gol.domain.layers.capa0_elo._formulas import expected_score
from horizonte_de_gol.domain.layers.capa0_elo.estimador import recorrer_historico
from horizonte_de_gol.domain.layers.capa0_elo.predictor import davidson_vectorizado

_COTAS_BUSQUEDA = (0.01, 0.99)
_EPS_LOG = 1e-15

# Codificacion del resultado real desde el equipo listado primero.
GANA_LOCAL, EMPATE, GANA_VISITANTE = 0, 1, 2


@dataclass(frozen=True)
class MuestraRolling:
    """Vectores alineados: expected score del local y resultado real (0=G, 1=E, 2=P)."""

    e_local: npt.NDArray[np.float64]
    resultado: npt.NDArray[np.int64]

    def __len__(self) -> int:
        return int(self.e_local.shape[0])


def reconstruir_rolling(historico: pd.DataFrame, config: ConfiguracionCapa0) -> MuestraRolling:
    """Expected score de cada partido con los ratings previos a el + resultado real."""
    ratings: dict[Equipo, float] = {}
    e_local: list[float] = []
    resultado: list[int] = []
    for paso in recorrer_historico(historico, config, ratings):
        e_a, _ = expected_score(paso.rating_local, paso.rating_visitante, paso.ventaja)
        e_local.append(e_a)
        if paso.score_local == 1.0:
            resultado.append(GANA_LOCAL)
        elif paso.score_local == 0.0:
            resultado.append(GANA_VISITANTE)
        else:
            resultado.append(EMPATE)
    return MuestraRolling(
        e_local=np.asarray(e_local, dtype=np.float64),
        resultado=np.asarray(resultado, dtype=np.int64),
    )


def log_loss_promedio(muestra: MuestraRolling, d: float) -> float:
    """Log-loss promedio del modelo Elo+Davidson con propension d sobre la muestra."""
    p_g, p_e, p_p, _ = davidson_vectorizado(muestra.e_local, d)
    probs = np.stack([p_g, p_e, p_p], axis=1)
    p_real = probs[np.arange(len(muestra)), muestra.resultado]
    return float(-np.mean(np.log(np.maximum(p_real, _EPS_LOG))))


def calibrar_d(
    historico: pd.DataFrame,
    config: ConfiguracionCapa0,
    fecha_corte: date,
) -> ResultadoCalibracionD:
    """Calibra d minimizando el log-loss rolling sobre los partidos previos a fecha_corte.

    Raises:
        ValueError: si no hay partidos antes de fecha_corte.
        RuntimeError: si el optimizador no converge o si d queda fuera de
            [0.15, 0.50] (rango esperado para futbol; fuera de el, casi
            seguro hay un bug en el pipeline). No se degrada a warning.
    """
    training = historico[historico["fecha"] < fecha_corte]
    if training.empty:
        raise ValueError(
            f"Training set vacio para fecha_corte={fecha_corte.isoformat()}: "
            f"no hay partidos antes de esa fecha."
        )

    muestra = reconstruir_rolling(training, config)
    resultado = minimize_scalar(
        lambda d: log_loss_promedio(muestra, float(d)),
        bounds=_COTAS_BUSQUEDA,
        method="bounded",
    )
    if not resultado.success:
        raise RuntimeError(f"La optimizacion de d no convergio: {resultado.message}")

    d_optimo = float(resultado.x)
    if not D_MINIMO_ESPERADO <= d_optimo <= D_MAXIMO_ESPERADO:
        raise RuntimeError(
            f"d_optimo={d_optimo:.4f} fuera del rango esperado "
            f"[{D_MINIMO_ESPERADO}, {D_MAXIMO_ESPERADO}]. Posible bug en el pipeline de "
            f"calibracion (con menos de ~500 partidos el estimador no es confiable)."
        )

    _, _, _, clamp = davidson_vectorizado(muestra.e_local, d_optimo)
    n_total = len(muestra)
    n_clamp = int(clamp.sum())
    return ResultadoCalibracionD(
        d_calibrado=d_optimo,
        log_loss_final=float(resultado.fun),
        n_partidos_training=n_total,
        n_partidos_clampeados=n_clamp,
        porcentaje_clampeados=round(n_clamp / n_total * 100, 2),
        iteraciones=int(resultado.nfev),
        fecha_corte=fecha_corte,
    )
