"""Formulas Dixon-Coles compartidas por el estimador (RF-003) y el predictor (RF-004).

Modulo privado y agnostico al dominio: recibe arrays y escalares, devuelve
arrays y escalares. No conoce Equipo ni TipoSede.

Parametrizacion (ADR-007), en escala logaritmica:

    log(lambda_local)     = mu + alpha_local     - beta_visitante + gamma * h_local
    log(lambda_visitante) = mu + alpha_visitante - beta_local     + gamma * h_visitante

alpha = ataque (mas alto, mas goles a favor), beta = defensa (mas alto, menos
goles en contra), mu = nivel global de goles, gamma = ventaja de local,
h = 1 si ese equipo juega en casa. La correccion tau de Dixon y Coles (1997)
ajusta los marcadores 0-0, 1-0, 0-1 y 1-1 con el parametro rho.
"""

import numpy as np
import numpy.typing as npt
from scipy.special import gammaln

MAX_GOLES = 8
"""La matriz de marcadores cubre 0..8 goles por equipo (RF-004)."""

TAU_MINIMO = 1e-10
"""tau puede quedar <= 0 con lambdas extremas y rho lejos de 0; se recorta aca."""

Array = npt.NDArray[np.float64]


def tau(
    goles_local: npt.NDArray[np.int64],
    goles_visitante: npt.NDArray[np.int64],
    lam: Array,
    mu: Array,
    rho: float,
) -> Array:
    """Factor de correccion de Dixon-Coles para cada partido (sin recortar)."""
    resultado = np.ones_like(lam)
    m00 = (goles_local == 0) & (goles_visitante == 0)
    m01 = (goles_local == 0) & (goles_visitante == 1)
    m10 = (goles_local == 1) & (goles_visitante == 0)
    m11 = (goles_local == 1) & (goles_visitante == 1)
    resultado[m00] = 1.0 - lam[m00] * mu[m00] * rho
    resultado[m01] = 1.0 + lam[m01] * rho
    resultado[m10] = 1.0 + mu[m10] * rho
    resultado[m11] = 1.0 - rho
    return resultado


def log_verosimilitud_y_gradiente(
    goles_local: npt.NDArray[np.int64],
    goles_visitante: npt.NDArray[np.int64],
    log_lam: Array,
    log_mu: Array,
    rho: float,
    pesos: Array,
) -> tuple[float, Array, Array, float]:
    """Log-verosimilitud ponderada y sus derivadas.

    Devuelve (ll, d_ll/d_log_lam por partido, d_ll/d_log_mu por partido,
    d_ll/d_rho). Las derivadas por partido ya vienen multiplicadas por el peso;
    el estimador las acumula sobre los parametros de cada equipo.

    Donde tau queda por debajo de TAU_MINIMO se usa el recorte y su derivada
    es cero (la funcion es constante en esa zona).
    """
    lam = np.exp(log_lam)
    mu = np.exp(log_mu)
    gl = goles_local.astype(np.float64)
    gv = goles_visitante.astype(np.float64)

    t = tau(goles_local, goles_visitante, lam, mu, rho)
    valido = t > TAU_MINIMO
    t_recortado = np.where(valido, t, TAU_MINIMO)

    ll_partido = (
        np.log(t_recortado)
        + gl * log_lam
        - lam
        - gammaln(gl + 1.0)
        + gv * log_mu
        - mu
        - gammaln(gv + 1.0)
    )
    ll = float(np.sum(pesos * ll_partido))

    # Derivadas de log Poisson respecto de log lambda: x - lambda.
    d_log_lam = gl - lam
    d_log_mu = gv - mu
    d_rho = np.zeros_like(lam)

    m00 = valido & (goles_local == 0) & (goles_visitante == 0)
    m01 = valido & (goles_local == 0) & (goles_visitante == 1)
    m10 = valido & (goles_local == 1) & (goles_visitante == 0)
    m11 = valido & (goles_local == 1) & (goles_visitante == 1)

    # (0,0): log(1 - lam*mu*rho)
    lm = lam[m00] * mu[m00]
    d_log_lam[m00] += -lm * rho / t[m00]
    d_log_mu[m00] += -lm * rho / t[m00]
    d_rho[m00] = -lm / t[m00]
    # (0,1): log(1 + lam*rho)
    d_log_lam[m01] += lam[m01] * rho / t[m01]
    d_rho[m01] = lam[m01] / t[m01]
    # (1,0): log(1 + mu*rho)
    d_log_mu[m10] += mu[m10] * rho / t[m10]
    d_rho[m10] = mu[m10] / t[m10]
    # (1,1): log(1 - rho)
    d_rho[m11] = -1.0 / t[m11]

    return ll, pesos * d_log_lam, pesos * d_log_mu, float(np.sum(pesos * d_rho))


def matriz_marcadores(lam: float, mu: float, rho: float) -> Array:
    """Matriz P(goles_local=i, goles_visitante=j), i, j en 0..MAX_GOLES.

    Poisson independientes corregidas por tau. tau negativo se recorta a 0 y
    la matriz se renormaliza para que sume 1 (la masa de mas de 8 goles y el
    recorte de tau se reparten proporcionalmente).
    """
    goles = np.arange(MAX_GOLES + 1, dtype=np.float64)
    log_fact = gammaln(goles + 1.0)
    p_local = np.exp(goles * np.log(lam) - lam - log_fact)
    p_visitante = np.exp(goles * np.log(mu) - mu - log_fact)
    matriz: Array = np.outer(p_local, p_visitante)
    matriz[0, 0] *= max(1.0 - lam * mu * rho, 0.0)
    matriz[0, 1] *= max(1.0 + lam * rho, 0.0)
    matriz[1, 0] *= max(1.0 + mu * rho, 0.0)
    matriz[1, 1] *= max(1.0 - rho, 0.0)
    total = float(matriz.sum())
    if not np.isfinite(total) or total <= 0.0:
        raise ValueError(f"Matriz Dixon-Coles degenerada (lambda={lam}, mu={mu}, rho={rho}).")
    normalizada: Array = matriz / total
    return normalizada


def agregar_wdl(matriz: Array) -> tuple[float, float, float]:
    """P(gana local), P(empate), P(gana visitante) a partir de la matriz."""
    p_w = float(np.tril(matriz, k=-1).sum())
    p_d = float(np.trace(matriz))
    p_l = float(np.triu(matriz, k=1).sum())
    return p_w, p_d, p_l
