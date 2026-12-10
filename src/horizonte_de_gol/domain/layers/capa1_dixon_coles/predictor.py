"""Capa 1 - prediccion W/D/L + matriz de marcadores via Dixon-Coles.

RF-004, ADR-007. Implementa CapaPredictiva.
"""

import math

from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    MatrizGoles,
    ParametrosCapa1,
    PrediccionWDL,
    TipoSede,
)
from horizonte_de_gol.domain.layers.capa1_dixon_coles._modelo import (
    agregar_wdl,
    matriz_marcadores,
)


def goles_esperados(
    parametros: ParametrosCapa1, contexto: ContextoPrediccion
) -> tuple[float, float]:
    """(lambda_local, lambda_visitante) del partido segun la sede."""
    partido = contexto.partido
    local = parametros.de(partido.equipo_local)
    visitante = parametros.de(partido.equipo_visitante)
    h_local = 1.0 if partido.tipo_sede is TipoSede.LOCAL else 0.0
    h_visitante = 1.0 if partido.tipo_sede is TipoSede.VISITANTE else 0.0
    lam = math.exp(
        parametros.intercepto + local.alpha - visitante.beta + parametros.gamma * h_local
    )
    mu = math.exp(
        parametros.intercepto + visitante.alpha - local.beta + parametros.gamma * h_visitante
    )
    return lam, mu


class Capa1Predictor:
    """Implementa CapaPredictiva (ADR-002): P(W)/P(D)/P(L) a partir de la matriz Dixon-Coles.

    Exige los parametros entrenados en el constructor (ADR-006): no hay
    valores por defecto que permitan predecir sin haber estimado.
    """

    def __init__(self, parametros: ParametrosCapa1) -> None:
        self._parametros = parametros

    @property
    def parametros(self) -> ParametrosCapa1:
        return self._parametros

    def matriz_goles(self, contexto: ContextoPrediccion) -> MatrizGoles:
        """Matriz 9x9 de marcadores (RF-004a), con la marca de baja confianza."""
        lam, mu = goles_esperados(self._parametros, contexto)
        partido = contexto.partido
        baja_confianza = (
            self._parametros.de(partido.equipo_local).baja_confianza
            or self._parametros.de(partido.equipo_visitante).baja_confianza
        )
        return MatrizGoles(
            matriz=matriz_marcadores(lam, mu, self._parametros.rho),
            baja_confianza=baja_confianza,
        )

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        """P(W)/P(D)/P(L) agregados de la matriz (RF-004b)."""
        p_w, p_d, p_l = agregar_wdl(self.matriz_goles(contexto).matriz)
        return PrediccionWDL(p_w=p_w, p_d=p_d, p_l=p_l)


def wdl_tiempo_extra(
    parametros: ParametrosCapa1, contexto: ContextoPrediccion, fraccion: float
) -> tuple[float, float, float]:
    """P(G)/P(E)/P(P) de un tramo de partido que dura `fraccion` de 90 minutos.

    Escala las tasas de gol (alargue de 30 minutos: fraccion = 1/3). Lo usa el
    Monte Carlo para las llaves (ADR-009).
    """
    if not 0.0 < fraccion <= 1.0:
        raise ValueError(f"fraccion debe estar en (0, 1], recibido {fraccion!r}")
    lam, mu = goles_esperados(parametros, contexto)
    return agregar_wdl(matriz_marcadores(lam * fraccion, mu * fraccion, parametros.rho))
