"""Todo lo que muestra la web, calculado una vez al arrancar (RNF-010, ADR-011).

Por request solo se predice un partido; el Monte Carlo, la evaluacion contra la
llave real y el backtest se calculan aca y quedan inmutables.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

import pandas as pd

from horizonte_de_gol.aplicacion.modelo import (
    ModeloCargado,
    RutasModelo,
    cargar_modelo,
)
from horizonte_de_gol.aplicacion.partidos import seleccionar_test_set
from horizonte_de_gol.aplicacion.torneo import (
    preparar_torneo,
    recorrido_real_del_dataset,
    simular_nivel,
)
from horizonte_de_gol.domain.backtesting.evaluador import (
    ETIQUETA_UNIFORME,
    ReporteBacktest,
    evaluar,
    resultado_real,
)
from horizonte_de_gol.domain.backtesting.torneo import (
    EvaluacionTorneo,
    RecorridoReal,
    evaluar_torneo,
)
from horizonte_de_gol.domain.entities import (
    RONDAS,
    ContextoPrediccion,
    Equipo,
    FinalProbable,
    Partido,
    PrediccionWDL,
    TipoSede,
)
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import (
    Capa1Predictor,
    goles_esperados,
)
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.web.configuracion import ConfiguracionWeb
from horizonte_de_gol.web.nombres import nombre_es

NIVELES = (0, 1, 2)
NOMBRE_NIVEL = {0: "Elo", 1: "Elo + Dixon-Coles", 2: "Elo + Dixon-Coles + factores"}
ETIQUETA_NIVEL = {0: "capa0", 1: "capa0+1", 2: "capa0+1+2"}
SEDES = ("neutral", "a", "b")
FUENTE_DATOS = "martj42/international_results (CC0)"
URL_FUENTE = "https://github.com/martj42/international_results"
N_MARCADORES = 5
N_ULTIMOS = 30
ANIOS_ACTIVA = 4
"""Una seleccion aparece en el ranking y en los selectores si jugo en los ultimos 4 anios."""
NOMBRE_RONDA = {
    "grupos": "Fase de grupos",
    "dieciseisavos": "Dieciseisavos",
    "octavos": "Octavos",
    "cuartos": "Cuartos",
    "semis": "Semifinal",
    "final": "Final",
    "campeon": "Campeón",
}


@dataclass(frozen=True)
class ProbabilidadesAB:
    """P(gana A), P(empate), P(gana B), desde el punto de vista de quien eligio A."""

    gana_a: float
    empate: float
    gana_b: float


@dataclass(frozen=True)
class AporteFactor:
    """Cuanto movio un factor de Capa 2 cada probabilidad (en proporcion, no en pp)."""

    nombre: str
    aplicado: bool
    cambio_a: float
    cambio_empate: float
    cambio_b: float


@dataclass(frozen=True)
class VistaPartido:
    """RF-015: todo lo que muestra la pagina Partido."""

    a: str
    b: str
    sede: str
    final: ProbabilidadesAB
    por_nivel: tuple[tuple[str, ProbabilidadesAB], ...]
    goles_a: float
    goles_b: float
    marcadores: tuple[tuple[int, int, float], ...]
    factores: tuple[AporteFactor, ...]
    pocos_datos: tuple[str, ...]
    datos_hasta: date


@dataclass(frozen=True)
class FilaRanking:
    """RF-016. `goles_a_favor`/`goles_en_contra`: contra un rival promedio en cancha neutral."""

    posicion: int
    equipo: str
    elo: float
    goles_a_favor: float | None
    goles_en_contra: float | None
    n_partidos: int | None


@dataclass(frozen=True)
class FilaRetro:
    """RF-017: probabilidades de una seleccion y hasta donde llego en la realidad."""

    equipo: str
    grupo: str
    p_clasifica: float
    p_octavos: float
    p_cuartos: float
    p_semis: float
    p_final: float
    p_campeon: float
    ronda_real: str


@dataclass(frozen=True)
class RetroNivel:
    nivel: int
    nombre: str
    filas: tuple[FilaRetro, ...]
    evaluacion: EvaluacionTorneo
    finales: tuple[FinalProbable, ...]


@dataclass(frozen=True)
class PartidoEvaluado:
    """Un partido posterior al corte con la prediccion del modelo retro (RF-018)."""

    fecha: date
    torneo: str
    local: str
    visitante: str
    goles_local: int
    goles_visitante: int
    prediccion: PrediccionWDL
    acierto: bool


@dataclass(frozen=True)
class HistorialAciertos:
    desde: date
    n_partidos: int
    aciertos: int
    log_loss: float
    log_loss_uniforme: float
    ultimos: tuple[PartidoEvaluado, ...]


@dataclass(frozen=True)
class SnapshotWeb:
    """Estado de solo lectura que comparten todas las requests."""

    modelo_actual: ModeloCargado
    historial_actual: HistorialPartidos
    datos_hasta_actual: date
    datos_hasta_retro: date
    equipos: tuple[str, ...]
    """Selecciones conocidas (con rating Elo): las que acepta RF-015."""
    activas: tuple[str, ...]
    """Las que jugaron en los ultimos ANIOS_ACTIVA anios, en orden alfabetico en castellano."""
    ranking: tuple[FilaRanking, ...]
    torneo_nombre: str
    real: RecorridoReal
    retro: Mapping[int, RetroNivel]
    n_simulaciones: int
    seed: int
    backtest: ReporteBacktest
    historial: HistorialAciertos

    equipos_conocidos: frozenset[str]

    def conoce(self, equipo: str) -> bool:
        return equipo in self.equipos_conocidos

    def predecir(self, a: str, b: str, sede: str) -> VistaPartido:
        """RF-015. Raises ValueError si la consulta no es valida (la web responde 400)."""
        if not (self.conoce(a) and self.conoce(b)):
            raise ValueError("selección desconocida")
        return vista_partido(
            self.modelo_actual, self.historial_actual, self.datos_hasta_actual, a, b, sede, 2
        )


def contexto_ab(
    historial: HistorialPartidos, fecha: date, a: str, b: str, sede: str
) -> tuple[ContextoPrediccion, bool]:
    """Contexto del partido A vs B y si quedo invertido (el dominio solo conoce local y neutral).

    Raises:
        ValueError: si A y B son el mismo equipo o la sede no es neutral, a ni b.
    """
    if a == b:
        raise ValueError("las dos selecciones son la misma")
    if sede not in SEDES:
        raise ValueError("sede inválida")
    invertido = sede == "b"
    local, visitante = (b, a) if invertido else (a, b)
    partido = Partido(
        Equipo(local),
        Equipo(visitante),
        fecha,
        TipoSede.NEUTRAL if sede == "neutral" else TipoSede.LOCAL,
    )
    return historial.contexto(partido), invertido


def vista_partido(
    modelo: ModeloCargado,
    historial: HistorialPartidos,
    datos_hasta: date,
    a: str,
    b: str,
    sede: str,
    nivel_final: int,
) -> VistaPartido:
    """RF-015/RF-020: probabilidades por nivel, goles, marcadores y factores de A vs B.

    `nivel_final` es el nivel que se muestra como prediccion (la barra).

    Raises:
        ValueError: si la consulta no es valida o el nivel no esta cargado.
    """
    if nivel_final not in modelo.predictores:
        raise ValueError(f"el nivel {nivel_final} no esta cargado")
    contexto, invertido = contexto_ab(historial, datos_hasta, a, b, sede)

    def desde_a(p: PrediccionWDL) -> ProbabilidadesAB:
        if invertido:
            return ProbabilidadesAB(gana_a=p.p_l, empate=p.p_d, gana_b=p.p_w)
        return ProbabilidadesAB(gana_a=p.p_w, empate=p.p_d, gana_b=p.p_l)

    predicciones = {n: modelo.predictores[n].predecir(contexto) for n in NIVELES}
    dc = modelo.dixon_coles
    lam, mu = goles_esperados(dc, contexto)
    matriz = Capa1Predictor(dc).matriz_goles(contexto)
    marcadores = tuple(
        (j, i, p) if invertido else (i, j, p)
        for i, j, p in matriz.marcadores_mas_probables(N_MARCADORES)
    )
    factores = tuple(
        AporteFactor(
            nombre=nombre,
            aplicado=c.delta.aplicado,
            cambio_a=c.cambio_p_l if invertido else c.cambio_p_w,
            cambio_empate=c.cambio_p_d,
            cambio_b=c.cambio_p_w if invertido else c.cambio_p_l,
        )
        for nombre, c in sorted(predicciones[2].desglose.items())
    )
    pocos_datos = tuple(
        e for e in (a, b) if (p := dc.equipos.get(Equipo(e))) is None or p.baja_confianza
    )
    return VistaPartido(
        a=a,
        b=b,
        sede=sede,
        final=desde_a(predicciones[nivel_final]),
        por_nivel=tuple((NOMBRE_NIVEL[n], desde_a(predicciones[n])) for n in NIVELES),
        goles_a=mu if invertido else lam,
        goles_b=lam if invertido else mu,
        marcadores=marcadores,
        factores=factores,
        pocos_datos=pocos_datos,
        datos_hasta=datos_hasta,
    )


def _activas(jugados: pd.DataFrame, hasta: date) -> frozenset[str]:
    desde = date(hasta.year - ANIOS_ACTIVA, hasta.month, min(hasta.day, 28))
    recientes = jugados[jugados["fecha"] >= desde]
    return frozenset(recientes["equipo_local"]) | frozenset(recientes["equipo_visitante"])


def ranking_elo(modelo: ModeloCargado, activas: frozenset[str]) -> tuple[FilaRanking, ...]:
    dc = modelo.dixon_coles
    ordenados = sorted(
        ((e, r) for e, r in modelo.artefactos.capa0.ratings.items() if e.nombre in activas),
        key=lambda par: (-par[1], par[0].nombre),
    )
    filas = []
    for posicion, (equipo, elo) in enumerate(ordenados, start=1):
        p = dc.equipos.get(equipo)
        propio = p is not None and not p.baja_confianza
        filas.append(
            FilaRanking(
                posicion=posicion,
                equipo=equipo.nombre,
                elo=elo,
                goles_a_favor=math.exp(dc.intercepto + p.alpha) if p and propio else None,
                goles_en_contra=math.exp(dc.intercepto - p.beta) if p and propio else None,
                n_partidos=p.n_partidos if p and propio else None,
            )
        )
    return tuple(filas)


def _ronda_real(equipo: Equipo, real: RecorridoReal) -> str:
    if equipo == real.campeon:
        return "campeon"
    for ronda in reversed(RONDAS):
        if equipo in real.participantes.get(ronda, frozenset()):
            return ronda
    return "grupos"


def historial_aciertos(
    modelo_retro: ModeloCargado, jugados: pd.DataFrame, desde: date, nivel_final: int = 2
) -> tuple[ReporteBacktest, HistorialAciertos]:
    """Backtest por nivel desde `desde` y los ultimos partidos con la prediccion de `nivel_final`.

    Raises:
        ValueError: si no hay partidos jugados desde `desde`.
    """
    partidos = seleccionar_test_set(jugados, desde, None, None)
    if not partidos:
        raise ValueError(f"no hay partidos jugados desde {desde} para el historial de aciertos")
    contexto = HistorialPartidos(jugados, modelo_retro.config.capa2).contexto
    reporte = evaluar(
        partidos, {ETIQUETA_NIVEL[n]: modelo_retro.predictores[n] for n in NIVELES}, contexto
    )
    final = reporte.de(ETIQUETA_NIVEL[nivel_final])
    torneos = dict(
        zip(
            zip(
                jugados["fecha"], jugados["equipo_local"], jugados["equipo_visitante"], strict=True
            ),
            jugados["torneo"],
            strict=True,
        )
    )
    ultimos = []
    for partido in partidos[-N_ULTIMOS:][::-1]:
        prediccion = modelo_retro.predictores[nivel_final].predecir(contexto(partido))
        probabilidades = {"W": prediccion.p_w, "D": prediccion.p_d, "L": prediccion.p_l}
        elegido = max(probabilidades, key=lambda k: probabilidades[k])
        assert partido.goles_local is not None and partido.goles_visitante is not None
        ultimos.append(
            PartidoEvaluado(
                fecha=partido.fecha,
                torneo=str(
                    torneos[
                        (
                            partido.fecha,
                            partido.equipo_local.nombre,
                            partido.equipo_visitante.nombre,
                        )
                    ]
                ),
                local=partido.equipo_local.nombre,
                visitante=partido.equipo_visitante.nombre,
                goles_local=partido.goles_local,
                goles_visitante=partido.goles_visitante,
                prediccion=prediccion,
                acierto=elegido == resultado_real(partido),
            )
        )
    assert final.accuracy is not None
    historial = HistorialAciertos(
        desde=desde,
        n_partidos=reporte.n_partidos,
        aciertos=round(final.accuracy * reporte.n_partidos),
        log_loss=final.log_loss,
        log_loss_uniforme=reporte.de(ETIQUETA_UNIFORME).log_loss,
        ultimos=tuple(ultimos),
    )
    return reporte, historial


def construir_snapshot(config: ConfiguracionWeb) -> SnapshotWeb:
    """Carga los dos modelos y precalcula todo.

    Raises:
        ErrorDeAplicacion: si falta un artefacto, el torneo es invalido o la llave real
            no se puede reconstruir (la web no arranca, RF-019).
        ValueError: si el dataset no alcanza para el historial o un artefacto no dice su
            fecha de corte.
    """
    if not config.dataset.exists():
        raise ValueError(f"no existe el dataset '{config.dataset}'")
    jugados = cargar_partidos_jugados(config.dataset)
    actual = cargar_modelo(
        list(NIVELES), RutasModelo.en_directorio(config.artefactos_actual, config.config)
    )
    preparado = preparar_torneo(
        config.torneo_retro,
        list(NIVELES),
        RutasModelo.en_directorio(config.artefactos_retro, config.config),
    )
    retro = preparado.modelo
    if actual.ratings_hasta is None or retro.ratings_hasta is None:
        raise ValueError("los ratings no dicen hasta que fecha se entrenaron: regeneralos")
    cortes_retro = {retro.ratings_hasta, retro.dixon_coles.fecha_referencia}
    if retro.artefactos.capa2 is not None:
        cortes_retro.add(retro.artefactos.capa2.fecha_corte)
    if len(cortes_retro) != 1:
        # El historial de aciertos arranca en el corte: todos los artefactos tienen que coincidir.
        raise ValueError(
            "los artefactos del modelo retro tienen fechas de corte distintas: "
            + ", ".join(sorted(f.isoformat() for f in cortes_retro))
        )
    if preparado.avisos:
        # Constitucion §7: la retro solo vale si el modelo no vio el torneo.
        raise ValueError("el modelo retro vio datos del torneo: " + " ".join(preparado.avisos))
    torneo_def = preparado.definicion
    real = recorrido_real_del_dataset(torneo_def, jugados, config.penales)

    niveles_retro = {}
    for nivel in NIVELES:
        resultado = simular_nivel(
            torneo_def, retro, nivel, jugados, config.n_simulaciones, config.seed
        )
        filas = tuple(
            FilaRetro(
                equipo=f.equipo.nombre,
                grupo=f.grupo,
                p_clasifica=f.p_clasifica,
                p_octavos=f.p_octavos,
                p_cuartos=f.p_cuartos,
                p_semis=f.p_semis,
                p_final=f.p_final,
                p_campeon=f.p_campeon,
                ronda_real=_ronda_real(f.equipo, real),
            )
            for f in resultado.equipos
        )
        niveles_retro[nivel] = RetroNivel(
            nivel=nivel,
            nombre=NOMBRE_NIVEL[nivel],
            filas=filas,
            evaluacion=evaluar_torneo(resultado, real),
            finales=resultado.finales_frecuentes,
        )

    backtest, historial = historial_aciertos(retro, jugados, retro.ratings_hasta)
    conocidas = {e.nombre for e in actual.artefactos.capa0.ratings}
    activas = _activas(jugados, actual.ratings_hasta) & conocidas
    return SnapshotWeb(
        modelo_actual=actual,
        historial_actual=HistorialPartidos(jugados, actual.config.capa2),
        datos_hasta_actual=actual.ratings_hasta,
        datos_hasta_retro=retro.ratings_hasta,
        equipos=tuple(sorted(conocidas)),
        equipos_conocidos=frozenset(conocidas),
        activas=tuple(sorted(activas, key=lambda n: (nombre_es(n).casefold(), n))),
        ranking=ranking_elo(actual, activas),
        torneo_nombre=torneo_def.nombre,
        real=real,
        retro=niveles_retro,
        n_simulaciones=config.n_simulaciones,
        seed=config.seed,
        backtest=backtest,
        historial=historial,
    )
