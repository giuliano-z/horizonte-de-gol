"""Orden por criterios de desempate y seleccion de clasificados (ADR-004, ADR-009).

`ordenar_por_criterios` es la unica implementacion de los desempates: la usa
el simulador vectorizado (100.000 simulaciones a la vez) y la usa
`ClassificationEngine` con una sola simulacion. Asi no hay dos versiones de
la misma regla que puedan divergir.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import numpy.typing as npt

from horizonte_de_gol.domain.entities.equipo import Equipo
from horizonte_de_gol.domain.entities.posicion_grupo import (
    CriterioClasificacion,
    PosicionGrupo,
    ResultadoClasificacion,
)

Array = npt.NDArray[np.float64]
Indices = npt.NDArray[np.intp]

_MENOS_ES_MEJOR = frozenset({"tarjetas"})


def ordenar_por_criterios(
    estadisticas: Mapping[str, npt.NDArray[np.int64] | Array],
    criterios: Sequence[str],
    rng: np.random.Generator,
) -> Indices:
    """Indices que ordenan del mejor al peor a lo largo del ultimo eje.

    `estadisticas`: un array por criterio, todos con la misma forma (..., n).
    Los criterios se aplican en orden; "sorteo" usa `rng` y rompe cualquier
    empate, asi que lo que venga despues no se mira. Sin "sorteo", un empate
    total conserva el orden de entrada (lexsort es estable).

    Raises:
        ValueError: si un criterio no tiene datos o no hay criterios.
    """
    if not criterios:
        raise ValueError("Hace falta al menos un criterio de orden.")
    forma: tuple[int, ...] | None = None
    claves: list[Array] = []
    for criterio in criterios:
        if criterio == "sorteo":
            if forma is None:
                forma = next(iter(estadisticas.values())).shape if estadisticas else None
            if forma is None:
                raise ValueError("'sorteo' necesita al menos otra estadistica para la forma.")
            claves.append(rng.random(forma))
            break
        if criterio not in estadisticas:
            raise ValueError(
                f"No hay datos para el criterio '{criterio}' (disponibles: {sorted(estadisticas)})."
            )
        valores = np.asarray(estadisticas[criterio], dtype=np.float64)
        if forma is not None and valores.shape != forma:
            raise ValueError("Todas las estadisticas tienen que tener la misma forma.")
        forma = valores.shape
        claves.append(valores if criterio in _MENOS_ES_MEJOR else -valores)
    # np.lexsort usa la ULTIMA clave como primaria: se invierten.
    return np.lexsort(tuple(reversed(claves)), axis=-1)


class ClassificationEngine:
    """Implementa ProtocoloSeleccionClasificados (ADR-004) para una simulacion."""

    def seleccionar(
        self,
        tablas_por_grupo: dict[str, list[PosicionGrupo]],
        criterio: CriterioClasificacion,
        rng: np.random.Generator,
    ) -> ResultadoClasificacion:
        """Primeros, segundos y mejores terceros a partir de las tablas finales.

        Cada tabla viene ordenada por posicion (1ro primero). Los terceros se
        ordenan con `criterio.criterios_desempate` y pasan los primeros
        `criterio.mejores_terceros`.

        Raises:
            ValueError: tablas mal ordenadas, cupos imposibles o terceros insuficientes.
        """
        grupos = sorted(tablas_por_grupo)
        for letra in grupos:
            posiciones = [p.posicion for p in tablas_por_grupo[letra]]
            if posiciones != list(range(1, len(posiciones) + 1)):
                raise ValueError(f"La tabla del grupo {letra} no esta ordenada 1..n.")
        for nombre, cupo in (("primeros", criterio.primeros), ("segundos", criterio.segundos)):
            if cupo not in (0, len(grupos)):
                raise ValueError(
                    f"{nombre}={cupo}: con {len(grupos)} grupos tiene que ser 0 o {len(grupos)}."
                )

        primeros = [tablas_por_grupo[g][0].equipo for g in grupos] if criterio.primeros else []
        segundos = [tablas_por_grupo[g][1].equipo for g in grupos] if criterio.segundos else []
        posiciones_bracket: dict[str, Equipo] = {}
        for g in grupos:
            if criterio.primeros:
                posiciones_bracket[f"1{g}"] = tablas_por_grupo[g][0].equipo
            if criterio.segundos:
                posiciones_bracket[f"2{g}"] = tablas_por_grupo[g][1].equipo

        mejores: list[Equipo] = []
        if criterio.mejores_terceros > 0:
            terceros = [tablas_por_grupo[g][2] for g in grupos if len(tablas_por_grupo[g]) >= 3]
            if len(terceros) < criterio.mejores_terceros:
                raise ValueError(
                    f"Se piden {criterio.mejores_terceros} mejores terceros y hay {len(terceros)}."
                )
            estadisticas = {
                "puntos": np.array([[t.puntos for t in terceros]]),
                "diferencia_goles": np.array([[t.diferencia_goles for t in terceros]]),
                "goles_a_favor": np.array([[t.goles_a_favor for t in terceros]]),
                "tarjetas": np.array([[t.tarjetas for t in terceros]]),
            }
            orden = ordenar_por_criterios(estadisticas, criterio.criterios_desempate, rng)[0]
            elegidos = [terceros[int(i)] for i in orden[: criterio.mejores_terceros]]
            mejores = [t.equipo for t in elegidos]
            for t in elegidos:
                posiciones_bracket[f"3{t.grupo}"] = t.equipo

        return ResultadoClasificacion(
            primeros=primeros,
            segundos=segundos,
            mejores_terceros=mejores,
            posiciones_bracket=posiciones_bracket,
        )
