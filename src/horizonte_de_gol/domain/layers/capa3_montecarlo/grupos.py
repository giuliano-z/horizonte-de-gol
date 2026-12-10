"""Capa 3 - fase de grupos vectorizada (RF-010, ADR-009).

Cada partido se sortea en dos pasos: primero el resultado G/E/P con la
prediccion final del pipeline, despues el marcador con la matriz Dixon-Coles
condicionada a ese resultado. Asi el resultado respeta todas las capas
activas y la diferencia de gol sale del modelo de goles.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from horizonte_de_gol.domain.layers.capa3_montecarlo.clasificacion import ordenar_por_criterios

Array = npt.NDArray[np.float64]
Enteros = npt.NDArray[np.int64]

_MASA_MINIMA = 1e-12


@dataclass(frozen=True)
class PartidoSorteable:
    """Un partido de grupo listo para sortear: indices locales al grupo y sus tablas."""

    local: int
    visitante: int
    p_wdl: tuple[float, float, float]
    celdas: tuple[npt.NDArray[np.intp], npt.NDArray[np.intp], npt.NDArray[np.intp]]
    acumuladas: tuple[Array, Array, Array]
    n_goles: int

    @classmethod
    def desde_matriz(
        cls, local: int, visitante: int, p_wdl: tuple[float, float, float], matriz: Array
    ) -> "PartidoSorteable":
        """Arma las CDF del marcador condicionadas a G (i>j), E (i=j) y P (i<j).

        Raises:
            ValueError: si un resultado con probabilidad > 0 no tiene masa en la matriz.
        """
        n = matriz.shape[0]
        i, j = np.indices(matriz.shape)
        plano = matriz.ravel()
        celdas = []
        acumuladas = []
        for mascara, p in zip(
            ((i > j).ravel(), (i == j).ravel(), (i < j).ravel()), p_wdl, strict=True
        ):
            indices = np.flatnonzero(mascara)
            masa = plano[indices]
            total = float(masa.sum())
            if total < _MASA_MINIMA:
                if p > 0.0:
                    raise ValueError(
                        "La matriz de marcadores no tiene masa para un resultado con "
                        f"probabilidad {p:.3g}."
                    )
                masa = np.ones_like(masa)
                total = float(masa.size)
            celdas.append(indices)
            acumuladas.append(np.cumsum(masa) / total)
        return cls(
            local=local,
            visitante=visitante,
            p_wdl=p_wdl,
            celdas=(celdas[0], celdas[1], celdas[2]),
            acumuladas=(acumuladas[0], acumuladas[1], acumuladas[2]),
            n_goles=n,
        )

    def sortear(self, rng: np.random.Generator, n: int) -> tuple[Enteros, Enteros]:
        """Goles (local, visitante) de `n` simulaciones."""
        p_w, p_d, _ = self.p_wdl
        u = rng.random(n)
        resultado = np.where(u < p_w, 0, np.where(u < p_w + p_d, 1, 2))
        v = rng.random(n)
        celda = np.empty(n, dtype=np.intp)
        for k in range(3):
            filas = resultado == k
            idx = np.searchsorted(self.acumuladas[k], v[filas], side="right")
            celda[filas] = self.celdas[k][np.minimum(idx, self.celdas[k].size - 1)]
        return (celda // self.n_goles).astype(np.int64), (celda % self.n_goles).astype(np.int64)


@dataclass(frozen=True)
class TablaGrupoSimulada:
    """Resultado de un grupo en `n` simulaciones.

    `orden[s, k]` es el indice (local al grupo) del equipo que termino k+1 en
    la simulacion s; las estadisticas estan por equipo local al grupo.
    """

    orden: npt.NDArray[np.intp]
    puntos: Enteros
    diferencia_goles: Enteros
    goles_a_favor: Enteros

    def estadistica_en_puesto(self, nombre: str, puesto: int) -> Enteros:
        """Valor de una estadistica del equipo que termino en `puesto` (0 = primero)."""
        valores: Enteros = getattr(self, nombre)
        columna = self.orden[:, puesto : puesto + 1]
        return np.take_along_axis(valores, columna, axis=1)[:, 0]


def simular_grupo(
    n_equipos: int,
    partidos: Sequence[PartidoSorteable],
    criterios: Sequence[str],
    rng: np.random.Generator,
    n_simulaciones: int,
) -> TablaGrupoSimulada:
    """Juega todos los partidos del grupo `n_simulaciones` veces y ordena la tabla."""
    puntos = np.zeros((n_simulaciones, n_equipos), dtype=np.int64)
    a_favor = np.zeros((n_simulaciones, n_equipos), dtype=np.int64)
    en_contra = np.zeros((n_simulaciones, n_equipos), dtype=np.int64)
    for partido in partidos:
        gl, gv = partido.sortear(rng, n_simulaciones)
        a_favor[:, partido.local] += gl
        en_contra[:, partido.local] += gv
        a_favor[:, partido.visitante] += gv
        en_contra[:, partido.visitante] += gl
        puntos[:, partido.local] += np.where(gl > gv, 3, np.where(gl == gv, 1, 0))
        puntos[:, partido.visitante] += np.where(gv > gl, 3, np.where(gl == gv, 1, 0))
    diferencia = a_favor - en_contra
    orden = ordenar_por_criterios(
        {"puntos": puntos, "diferencia_goles": diferencia, "goles_a_favor": a_favor},
        criterios,
        rng,
    )
    return TablaGrupoSimulada(
        orden=orden, puntos=puntos, diferencia_goles=diferencia, goles_a_favor=a_favor
    )
