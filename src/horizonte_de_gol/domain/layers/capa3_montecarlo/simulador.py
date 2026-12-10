"""Capa 3 - Monte Carlo de torneo completo (RF-010/011/012, ADR-009).

Antes de simular se precalcula todo lo que depende del modelo: el sorteo de
cada partido de grupo y P(eliminar al rival) para cada par posible de la
llave. Despues cada fase corre vectorizada sobre las N simulaciones a la vez,
con un unico np.random.Generator creado desde el seed (RNF-003).

Todos los partidos se evaluan con la informacion disponible al inicio del
torneo (`fecha_inicio`): la Capa 2 no se actualiza con resultados simulados.
"""

from collections.abc import Callable
from dataclasses import replace

import numpy as np
import numpy.typing as npt

from horizonte_de_gol.domain.entities import (
    RONDAS,
    ContextoPrediccion,
    DefinicionTorneo,
    Equipo,
    FinalProbable,
    ParametrosCapa1,
    Partido,
    ProbabilidadesEquipo,
    ResultadoTorneo,
    TipoSede,
)
from horizonte_de_gol.domain.interfaces import CapaPredictiva
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import (
    Capa1Predictor,
    wdl_tiempo_extra,
)
from horizonte_de_gol.domain.layers.capa3_montecarlo.bracket import (
    CupoTercero,
    LlaveSimulada,
    ProbabilidadesCruce,
    asignar_terceros,
    simular_llave,
)
from horizonte_de_gol.domain.layers.capa3_montecarlo.clasificacion import ordenar_por_criterios
from horizonte_de_gol.domain.layers.capa3_montecarlo.grupos import (
    PartidoSorteable,
    TablaGrupoSimulada,
    simular_grupo,
)

Array = npt.NDArray[np.float64]
Indices = npt.NDArray[np.intp]

FRACCION_ALARGUE = 1.0 / 3.0
"""El alargue dura 30 de 90 minutos: las tasas de gol se escalan por 1/3."""

P_PENALES = 0.5
"""Los penales se tratan como una moneda (ADR-009)."""

N_FINALES = 10

ContextoDe = Callable[[Partido], ContextoPrediccion]


class SimuladorTorneo:
    """Implementa interfaces.SimuladorTorneo.

    Args:
        definicion: torneo a simular.
        predictor: predictor_final del pipeline (decide G/E/P de cada partido).
        parametros_dc: Dixon-Coles, para el marcador dado el resultado y el alargue.
            Es obligatorio aunque el predictor sea Capa 0: sin modelo de goles no
            hay diferencia de gol ni alargue.
        contexto: arma el ContextoPrediccion de un partido (historial hasta el
            inicio del torneo).

    Raises:
        ValueError: si el torneo pide un criterio que el simulador no modela.
    """

    def __init__(
        self,
        definicion: DefinicionTorneo,
        predictor: CapaPredictiva,
        parametros_dc: ParametrosCapa1,
        contexto: ContextoDe,
    ) -> None:
        sin_datos = {"tarjetas"} & (
            set(definicion.criterios_grupo) | set(definicion.criterio.criterios_desempate)
        )
        if sin_datos:
            raise ValueError(
                f"El simulador no modela {sorted(sin_datos)}: sacalo de los criterios del torneo."
            )
        self._definicion = definicion
        self._predictor = predictor
        self._parametros_dc = parametros_dc
        self._contexto = contexto
        self._equipos = definicion.equipos
        self._indice = {e: i for i, e in enumerate(self._equipos)}
        self._letras = sorted(definicion.grupos)
        self._partidos = {letra: self._preparar_grupo(letra) for letra in self._letras}
        self._cupos = self._cupos_terceros()
        self._sedes = {
            c.id: self._indice.get(Equipo(c.pais_sede)) if c.pais_sede else None
            for c in definicion.llave
        }
        self._probabilidades = self._probabilidades_cruce()
        self._asignaciones: dict[int, list[int]] = {}

    @property
    def probabilidades_cruce(self) -> ProbabilidadesCruce:
        return self._probabilidades

    def simular(self, n_simulaciones: int, seed: int) -> ResultadoTorneo:
        """Corre el torneo `n_simulaciones` veces. Mismo seed, mismo resultado (RNF-003).

        Raises:
            ValueError: si n_simulaciones < 1.
        """
        if n_simulaciones < 1:
            raise ValueError(f"n_simulaciones debe ser >= 1, recibido {n_simulaciones}")
        rng = np.random.default_rng(seed)
        n_equipos = len(self._equipos)
        tablas: dict[str, TablaGrupoSimulada] = {}
        for letra in self._letras:
            tablas[letra] = simular_grupo(
                len(self._definicion.grupos[letra]),
                self._partidos[letra],
                self._definicion.criterios_grupo,
                rng,
                n_simulaciones,
            )

        miembros = {
            letra: np.array([self._indice[e] for e in self._definicion.grupos[letra]])
            for letra in self._letras
        }
        posiciones = {letra: miembros[letra][tablas[letra].orden] for letra in self._letras}
        conteo_posicion = {
            letra: [
                np.bincount(posiciones[letra][:, k], minlength=n_equipos)
                for k in range(posiciones[letra].shape[1])
            ]
            for letra in self._letras
        }

        origenes: dict[str, Indices] = {}
        for letra in self._letras:
            origenes[f"1{letra}"] = posiciones[letra][:, 0]
            origenes[f"2{letra}"] = posiciones[letra][:, 1]
        conteo_tercero = np.zeros(n_equipos, dtype=np.int64)
        if self._cupos:
            terceros, conteo_tercero = self._mejores_terceros(tablas, posiciones, rng)
            origenes.update(terceros)

        llave = simular_llave(
            self._definicion.llave, origenes, self._sedes, self._probabilidades, rng
        )
        return self._resumir(n_simulaciones, seed, conteo_posicion, conteo_tercero, llave)

    # --- precalculo -----------------------------------------------------------------

    def _contexto_inicial(self, partido: Partido) -> ContextoPrediccion:
        return self._contexto(replace(partido, fecha=self._definicion.fecha_inicio))

    def _preparar_grupo(self, letra: str) -> list[PartidoSorteable]:
        equipos = self._definicion.grupos[letra]
        local_de = {e: i for i, e in enumerate(equipos)}
        dc = Capa1Predictor(self._parametros_dc)
        preparados = []
        for partido in self._definicion.partidos_grupo:
            if partido.equipo_local not in local_de:
                continue
            contexto = self._contexto_inicial(partido)
            p = self._predictor.predecir(contexto)
            preparados.append(
                PartidoSorteable.desde_matriz(
                    local_de[partido.equipo_local],
                    local_de[partido.equipo_visitante],
                    (p.p_w, p.p_d, p.p_l),
                    dc.matriz_goles(contexto).matriz,
                )
            )
        return preparados

    def _p_elimina(self, a: Equipo, b: Equipo, sede: TipoSede) -> float:
        """P(a elimina a b): 90 minutos con el pipeline; si empatan, alargue DC y penales."""
        contexto = self._contexto_inicial(Partido(a, b, self._definicion.fecha_inicio, sede))
        p = self._predictor.predecir(contexto)
        alargue_w, alargue_d, _ = wdl_tiempo_extra(self._parametros_dc, contexto, FRACCION_ALARGUE)
        return p.p_w + p.p_d * (alargue_w + alargue_d * P_PENALES)

    def _probabilidades_cruce(self) -> ProbabilidadesCruce:
        n = len(self._equipos)
        neutral = np.full((n, n), 0.5)
        for i in range(n):
            for j in range(i + 1, n):
                p = self._p_elimina(self._equipos[i], self._equipos[j], TipoSede.NEUTRAL)
                neutral[i, j] = p
                neutral[j, i] = 1.0 - p
        como_local: dict[int, Array] = {}
        for anfitrion in {s for s in self._sedes.values() if s is not None}:
            fila = np.full(n, 0.5)
            for j in range(n):
                if j != anfitrion:
                    fila[j] = self._p_elimina(
                        self._equipos[anfitrion], self._equipos[j], TipoSede.LOCAL
                    )
            como_local[anfitrion] = fila
        return ProbabilidadesCruce(neutral=neutral, como_local=como_local)

    def _cupos_terceros(self) -> list[CupoTercero]:
        cupos = []
        for cruce in self._definicion.llave:
            for lado, origen in (("a", cruce.origen_a), ("b", cruce.origen_b)):
                if origen.startswith("3"):
                    cupos.append(CupoTercero(cruce.id, lado, frozenset(origen[1:])))
        return cupos

    # --- fases ----------------------------------------------------------------------

    def _mejores_terceros(
        self,
        tablas: dict[str, TablaGrupoSimulada],
        posiciones: dict[str, Indices],
        rng: np.random.Generator,
    ) -> tuple[dict[str, Indices], npt.NDArray[np.int64]]:
        """Elige los mejores terceros y los ubica en sus cupos de la llave."""
        n_simulaciones = next(iter(posiciones.values())).shape[0]
        estadisticas = {
            nombre: np.stack(
                [tablas[g].estadistica_en_puesto(nombre, 2) for g in self._letras], axis=1
            )
            for nombre in ("puntos", "diferencia_goles", "goles_a_favor")
        }
        orden = ordenar_por_criterios(
            estadisticas, self._definicion.criterio.criterios_desempate, rng
        )
        elegidos = orden[:, : self._definicion.criterio.mejores_terceros]
        terceros = np.stack([posiciones[g][:, 2] for g in self._letras], axis=1)
        filas = np.arange(n_simulaciones)[:, None]
        conteo = np.bincount(terceros[filas, elegidos].ravel(), minlength=len(self._equipos))

        mascaras = (np.int64(1) << elegidos.astype(np.int64)).sum(axis=1)
        unicas, inversa = np.unique(mascaras, return_inverse=True)
        tabla = np.array([self._asignacion(int(m)) for m in unicas], dtype=np.intp)
        grupo_por_cupo = tabla[inversa.ravel()]
        resueltos = {
            cupo.clave: terceros[np.arange(n_simulaciones), grupo_por_cupo[:, k]]
            for k, cupo in enumerate(self._cupos)
        }
        return resueltos, conteo

    def _asignacion(self, mascara: int) -> list[int]:
        """Indice de grupo (en self._letras) que va a cada cupo, para una combinacion."""
        if mascara not in self._asignaciones:
            grupos = frozenset(g for k, g in enumerate(self._letras) if mascara >> k & 1)
            asignacion = asignar_terceros(self._cupos, grupos)
            self._asignaciones[mascara] = [
                self._letras.index(asignacion[c.clave]) for c in self._cupos
            ]
        return self._asignaciones[mascara]

    def _resumir(
        self,
        n_simulaciones: int,
        seed: int,
        conteo_posicion: dict[str, list[npt.NDArray[np.int64]]],
        conteo_tercero: npt.NDArray[np.int64],
        llave: LlaveSimulada,
    ) -> ResultadoTorneo:
        n_equipos = len(self._equipos)
        rondas_jugadas = [r for r in RONDAS if any(c.ronda == r for c in self._definicion.llave)]
        alcanza = {r: np.zeros(n_equipos, dtype=np.int64) for r in rondas_jugadas}
        clasifica = np.zeros(n_equipos, dtype=np.int64)
        for cruce in self._definicion.llave:
            a, b = llave.jugadores[cruce.id]
            alcanza[cruce.ronda] += np.bincount(a, minlength=n_equipos)
            alcanza[cruce.ronda] += np.bincount(b, minlength=n_equipos)
            for lado, origen in ((a, cruce.origen_a), (b, cruce.origen_b)):
                if not origen.startswith("W"):
                    clasifica += np.bincount(lado, minlength=n_equipos)
        final = self._definicion.llave[-1]
        campeon = np.bincount(llave.ganadores[final.id], minlength=n_equipos)

        def p_ronda(i: int, ronda: str) -> float:
            if ronda in alcanza:
                return float(alcanza[ronda][i]) / n_simulaciones
            return float(clasifica[i]) / n_simulaciones

        filas = []
        for letra in self._letras:
            for equipo in self._definicion.grupos[letra]:
                i = self._indice[equipo]
                filas.append(
                    ProbabilidadesEquipo(
                        equipo=equipo,
                        grupo=letra,
                        p_posicion=tuple(
                            float(c[i]) / n_simulaciones for c in conteo_posicion[letra]
                        ),
                        p_mejor_tercero=float(conteo_tercero[i]) / n_simulaciones,
                        p_clasifica=float(clasifica[i]) / n_simulaciones,
                        p_octavos=p_ronda(i, "octavos"),
                        p_cuartos=p_ronda(i, "cuartos"),
                        p_semis=p_ronda(i, "semis"),
                        p_final=p_ronda(i, "final"),
                        p_campeon=float(campeon[i]) / n_simulaciones,
                    )
                )
        filas.sort(key=lambda f: (-f.p_campeon, f.equipo.nombre))

        a, b = llave.jugadores[final.id]
        claves = np.minimum(a, b) * n_equipos + np.maximum(a, b)
        frecuencia = np.bincount(claves, minlength=n_equipos * n_equipos)
        top = [int(k) for k in np.argsort(-frecuencia, kind="stable")[:N_FINALES]]
        finales = tuple(
            FinalProbable(
                self._equipos[k // n_equipos],
                self._equipos[k % n_equipos],
                float(frecuencia[k]) / n_simulaciones,
            )
            for k in top
            if frecuencia[k] > 0
        )
        return ResultadoTorneo(
            torneo=self._definicion.nombre,
            n_simulaciones=n_simulaciones,
            seed=seed,
            equipos=tuple(filas),
            finales_frecuentes=finales,
        )
