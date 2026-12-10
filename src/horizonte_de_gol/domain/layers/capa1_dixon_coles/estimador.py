"""Capa 1 - estimacion de parametros Dixon-Coles. RF-003, ADR-007.

Dominio puro (ADR-006): recibe el historico ya cargado, los ratings Elo
vigentes a la fecha de referencia y devuelve los parametros. No persiste nada.
"""

from collections import Counter
from collections.abc import Mapping
from datetime import date

import numpy as np
import numpy.typing as npt
import pandas as pd
from scipy.optimize import minimize

from horizonte_de_gol.domain.entities import (
    ConfiguracionCapa1,
    DiagnosticoDixonColes,
    Equipo,
    ParametrosCapa1,
    ParametrosEquipoDC,
    TipoSede,
)
from horizonte_de_gol.domain.entities.parametros import RHO_MAXIMO_ABSOLUTO
from horizonte_de_gol.domain.layers.capa1_dixon_coles._modelo import (
    log_verosimilitud_y_gradiente,
)

ESCALA_ELO = 400.0
"""z = (Elo - rating_inicial) / 400 es la variable del prior Elo -> (alpha, beta)."""

_MAX_ITERACIONES = 2000

Array = npt.NDArray[np.float64]


class EstimadorDixonColes:
    """Implementa Estimador[tuple[ParametrosCapa1, DiagnosticoDixonColes]] (RF-003).

    Ajusta por maxima verosimilitud penalizada (MAP con prior N(0, sigma^2)
    sobre alpha y beta) los partidos jugados antes de `fecha_referencia`,
    ponderados por e^(-xi * dias). Los equipos con menos de
    `min_partidos_para_estimacion` partidos en la ventana reciben alpha/beta
    de una regresion lineal sobre su Elo y quedan marcados de baja confianza.
    """

    def __init__(
        self,
        config: ConfiguracionCapa1,
        ratings_elo: Mapping[Equipo, float],
        rating_inicial: float,
        fecha_referencia: date,
    ) -> None:
        self._config = config
        self._ratings_elo = ratings_elo
        self._rating_inicial = rating_inicial
        self._fecha_referencia = fecha_referencia

    def estimar(self, historico: pd.DataFrame) -> tuple[ParametrosCapa1, DiagnosticoDixonColes]:
        """Ajusta Dixon-Coles.

        Raises:
            ValueError: si no hay partidos en la ventana, si no hay equipos con
                datos suficientes o si tipo_sede tiene un valor invalido.
            RuntimeError: si el optimizador no converge o rho termina en la cota
                (casi seguro un bug o datos corruptos). No se degrada a warning.
        """
        ventana = self._ventana(historico)
        estimables = _equipos_estimables(ventana, self._config.min_partidos_para_estimacion)
        if len(estimables) < 2:
            raise ValueError(
                f"Menos de 2 equipos con {self._config.min_partidos_para_estimacion}+ partidos "
                f"antes de {self._fecha_referencia.isoformat()}: no se puede ajustar Dixon-Coles."
            )
        ajuste = ventana[
            ventana["equipo_local"].isin(estimables) & ventana["equipo_visitante"].isin(estimables)
        ]
        nombres = sorted(estimables)
        theta, ll, iteraciones = self._ajustar(ajuste, nombres)

        n = len(nombres)
        # La verosimilitud no cambia si se corre todo alpha (o beta) en una
        # constante y el intercepto la compensa. El prior ya empuja las medias a
        # 0, pero el optimizador corta antes de anularlas del todo: se centran
        # explicitamente, sin cambiar ninguna prediccion (ADR-007).
        media_alpha, media_beta = float(theta[:n].mean()), float(theta[n : 2 * n].mean())
        alpha = theta[:n] - media_alpha
        beta = theta[n : 2 * n] - media_beta
        intercepto = float(theta[2 * n]) + media_alpha - media_beta
        gamma, rho = float(theta[2 * n + 1]), float(theta[-1])

        conteo = _conteo_partidos(ventana)
        equipos: dict[Equipo, ParametrosEquipoDC] = {
            Equipo(nombre): ParametrosEquipoDC(
                alpha=float(alpha[i]),
                beta=float(beta[i]),
                baja_confianza=False,
                n_partidos=conteo[nombre],
            )
            for i, nombre in enumerate(nombres)
        }

        prior = _regresion_elo([self._z(Equipo(nombre)) for nombre in nombres], alpha, beta)
        # Solo equipos con Elo o con partidos en la ventana: nada posterior a la
        # fecha de referencia entra al artefacto (ni siquiera un nombre).
        sin_datos = (
            {e.nombre for e in self._ratings_elo}
            | set(ventana["equipo_local"].astype(str))
            | set(ventana["equipo_visitante"].astype(str))
        ) - estimables
        for nombre in sorted(sin_datos):
            a, b = prior(self._z(Equipo(nombre)))
            equipos[Equipo(nombre)] = ParametrosEquipoDC(
                alpha=a, beta=b, baja_confianza=True, n_partidos=conteo.get(nombre, 0)
            )
        a0, b0 = prior(0.0)

        parametros = ParametrosCapa1(
            equipos=equipos,
            intercepto=intercepto,
            gamma=gamma,
            rho=rho,
            por_defecto=ParametrosEquipoDC(alpha=a0, beta=b0, baja_confianza=True, n_partidos=0),
            fecha_referencia=self._fecha_referencia,
        )
        diagnostico = DiagnosticoDixonColes(
            log_verosimilitud=ll,
            n_partidos=len(ajuste),
            n_equipos_estimados=n,
            n_equipos_baja_confianza=len(sin_datos),
            iteraciones=iteraciones,
            fecha_referencia=self._fecha_referencia,
        )
        return parametros, diagnostico

    # ── internos ─────────────────────────────────────────────────────

    def _z(self, equipo: Equipo) -> float:
        return (self._ratings_elo.get(equipo, self._rating_inicial) - self._rating_inicial) / (
            ESCALA_ELO
        )

    def _ventana(self, historico: pd.DataFrame) -> pd.DataFrame:
        """Partidos jugados antes de la fecha de referencia con peso suficiente."""
        fechas = pd.to_datetime(historico["fecha"])
        referencia = pd.Timestamp(self._fecha_referencia)
        previos = historico[fechas < referencia].copy()
        if previos.empty:
            referencia_txt = self._fecha_referencia.isoformat()
            raise ValueError(f"Training set vacio: no hay partidos antes de {referencia_txt}.")
        dias = (referencia - pd.to_datetime(previos["fecha"])).dt.days.to_numpy(dtype=np.float64)
        previos["peso"] = np.exp(-self._config.xi * dias)
        ventana = previos[previos["peso"] >= self._config.peso_minimo_partido]
        if ventana.empty:
            raise ValueError(
                "Ningun partido supera peso_minimo_partido="
                f"{self._config.peso_minimo_partido} antes de {self._fecha_referencia.isoformat()}."
            )
        sedes = ventana["tipo_sede"].astype(str)
        invalidas = set(sedes) - {s.value for s in TipoSede}
        if invalidas:
            raise ValueError(f"tipo_sede invalido en el historico: {sorted(invalidas)}")
        return ventana

    def _ajustar(self, partidos: pd.DataFrame, nombres: list[str]) -> tuple[Array, float, int]:
        n = len(nombres)
        indice = {nombre: i for i, nombre in enumerate(nombres)}
        i_local = partidos["equipo_local"].map(indice).to_numpy(dtype=np.int64)
        i_visit = partidos["equipo_visitante"].map(indice).to_numpy(dtype=np.int64)
        goles_l = partidos["goles_local"].to_numpy(dtype=np.int64)
        goles_v = partidos["goles_visitante"].to_numpy(dtype=np.int64)
        sede = partidos["tipo_sede"].astype(str).to_numpy()
        h_local = (sede == TipoSede.LOCAL.value).astype(np.float64)
        h_visit = (sede == TipoSede.VISITANTE.value).astype(np.float64)
        pesos = partidos["peso"].to_numpy(dtype=np.float64)
        escala = float(pesos.sum())
        precision_prior = 1.0 / self._config.sigma_prior**2

        def objetivo(theta: Array) -> tuple[float, Array]:
            alpha, beta = theta[:n], theta[n : 2 * n]
            intercepto, gamma, rho = theta[2 * n], theta[2 * n + 1], float(theta[2 * n + 2])
            log_lam = intercepto + alpha[i_local] - beta[i_visit] + gamma * h_local
            log_mu = intercepto + alpha[i_visit] - beta[i_local] + gamma * h_visit
            ll, d_lam, d_mu, d_rho = log_verosimilitud_y_gradiente(
                goles_l, goles_v, log_lam, log_mu, rho, pesos
            )
            d_alpha = np.bincount(i_local, d_lam, n) + np.bincount(i_visit, d_mu, n)
            d_beta = -np.bincount(i_visit, d_lam, n) - np.bincount(i_local, d_mu, n)
            grad_ll = np.concatenate(
                [
                    d_alpha,
                    d_beta,
                    [d_lam.sum() + d_mu.sum(), (d_lam * h_local).sum() + (d_mu * h_visit).sum()],
                    [d_rho],
                ]
            )
            penal = 0.5 * precision_prior * float(alpha @ alpha + beta @ beta)
            grad_penal = np.zeros_like(theta)
            grad_penal[: 2 * n] = precision_prior * theta[: 2 * n]
            valor = (-ll + penal) / escala
            return valor, (-grad_ll + grad_penal) / escala

        media_goles = float(
            np.average(np.concatenate([goles_l, goles_v]), weights=np.tile(pesos, 2))
        )
        theta0 = np.zeros(2 * n + 3)
        theta0[2 * n] = np.log(max(media_goles, 0.1))
        cotas = [(None, None)] * (2 * n + 2) + [(-RHO_MAXIMO_ABSOLUTO, RHO_MAXIMO_ABSOLUTO)]
        resultado = minimize(
            objetivo,
            theta0,
            jac=True,
            method="L-BFGS-B",
            bounds=cotas,
            options={"maxiter": _MAX_ITERACIONES, "gtol": 1e-8, "ftol": 1e-12},
        )
        if not resultado.success:
            raise RuntimeError(f"La estimacion Dixon-Coles no convergio: {resultado.message}")
        rho = float(resultado.x[-1])
        if abs(rho) >= RHO_MAXIMO_ABSOLUTO - 1e-6:
            raise RuntimeError(
                f"rho={rho:.4f} quedo en la cota +-{RHO_MAXIMO_ABSOLUTO}: el ajuste no es "
                "creible (revisar el dataset)."
            )
        theta = np.asarray(resultado.x, dtype=np.float64)
        penal = 0.5 * precision_prior * float(theta[: 2 * n] @ theta[: 2 * n])
        ll = -float(resultado.fun) * escala + penal
        return theta, ll, int(resultado.nit)


def _conteo_partidos(partidos: pd.DataFrame) -> Counter[str]:
    conteo: Counter[str] = Counter(partidos["equipo_local"].astype(str))
    conteo.update(partidos["equipo_visitante"].astype(str))
    return conteo


def _equipos_estimables(ventana: pd.DataFrame, minimo: int) -> set[str]:
    """Equipos con al menos `minimo` partidos contra otros equipos estimables.

    Se itera porque sacar a un equipo con pocos partidos le resta partidos a
    sus rivales; el conjunto converge en pocas vueltas.
    """
    candidatos = set(ventana["equipo_local"].astype(str)) | set(
        ventana["equipo_visitante"].astype(str)
    )
    while True:
        sub = ventana[
            ventana["equipo_local"].isin(candidatos) & ventana["equipo_visitante"].isin(candidatos)
        ]
        conteo = _conteo_partidos(sub)
        nuevos = {e for e in candidatos if conteo[e] >= minimo}
        if nuevos == candidatos:
            return nuevos
        candidatos = nuevos


def _regresion_elo(z: list[float], alpha: Array, beta: Array) -> "_PriorElo":
    """Ajusta alpha ~ a0 + a1*z y beta ~ b0 + b1*z sobre los equipos estimados."""
    x = np.column_stack([np.ones(len(z)), np.asarray(z, dtype=np.float64)])
    if np.ptp(x[:, 1]) == 0.0:
        raise ValueError(
            "Todos los equipos estimados tienen el mismo Elo: no hay prior Elo posible."
        )
    coef_alpha = np.linalg.lstsq(x, alpha, rcond=None)[0]
    coef_beta = np.linalg.lstsq(x, beta, rcond=None)[0]
    return _PriorElo(
        float(coef_alpha[0]), float(coef_alpha[1]), float(coef_beta[0]), float(coef_beta[1])
    )


class _PriorElo:
    """Recta Elo -> (alpha, beta) para equipos con pocos datos (RF-003, fallback)."""

    def __init__(self, a0: float, a1: float, b0: float, b1: float) -> None:
        self._a0, self._a1, self._b0, self._b1 = a0, a1, b0, b1

    def __call__(self, z: float) -> tuple[float, float]:
        return self._a0 + self._a1 * z, self._b0 + self._b1 * z
