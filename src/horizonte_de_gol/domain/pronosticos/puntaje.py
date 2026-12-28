"""Puntaje de los pronosticos publicados contra el resultado a los 90 minutos (RF-024)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum

from horizonte_de_gol.domain.backtesting.metricas import (
    RESULTADOS,
    accuracy,
    brier_score,
    log_loss,
)
from horizonte_de_gol.domain.entities import PrediccionWDL, TipoSede
from horizonte_de_gol.domain.pronosticos.calendario import Cruce, Exclusion, Fase, Tanda, Torneo
from horizonte_de_gol.domain.pronosticos.pronostico import Pronostico, TandaPublicada

HORA_ARGENTINA = timezone(timedelta(hours=-3))
DIAS_SIN_RESULTADO = 7


class ResultadosIncoherentesError(ValueError):
    """La fuente trae un partido repetido o con el local y el visitante cambiados."""


class Estado(str, Enum):
    PUNTUADO = "puntuado"
    PENDIENTE = "pendiente"
    SIN_RESULTADO = "sin_resultado"
    FUERA_DE_TERMINO = "fuera_de_termino"
    EXCLUIDO = "excluido"
    NO_PUBLICADO = "no_publicado"


@dataclass(frozen=True)
class PartidoFuente:
    """Un partido terminado segun la fuente. En ELIMINACION los goles suman el alargue."""

    torneo: str
    fase: Fase
    fecha: date
    hora: time | None
    local: str
    visitante: str
    goles_local: int
    goles_visitante: int


@dataclass(frozen=True)
class Marcador:
    """Resultado a los 90 minutos y cuando se jugo (hora argentina)."""

    fecha: date
    hora: time | None
    goles_local: int
    goles_visitante: int
    fuente: str | None = None
    detalle: str | None = None

    @property
    def signo(self) -> str:
        """W, D o L desde el local."""
        if self.goles_local == self.goles_visitante:
            return "D"
        return "W" if self.goles_local > self.goles_visitante else "L"


@dataclass(frozen=True)
class PartidoEvaluado:
    cruce: Cruce
    estado: Estado
    pronostico: Pronostico | None
    marcador: Marcador | None = None
    exclusion: Exclusion | None = None
    problema: str | None = None
    """Por que no se pudo leer su resultado; queda pendiente hasta que se corrija."""

    @property
    def acierto(self) -> bool | None:
        """Si el resultado mas probable fue el que paso; None si no puntua."""
        if self.estado is not Estado.PUNTUADO or not self.pronostico or not self.marcador:
            return None
        return accuracy([self.pronostico.prediccion], [self.marcador.signo]) == 1.0


@dataclass(frozen=True)
class PuntajeModelo:
    aciertos: int
    log_loss: float
    brier: float


@dataclass(frozen=True)
class Resumen:
    """El modelo y las dos referencias, sobre los mismos `n_partidos` (R8)."""

    n_partidos: int
    modelo: PuntajeModelo
    historica: PuntajeModelo
    aciertos_local: int


def _hallados(
    torneo: Torneo, tanda: Tanda, cruce: Cruce, partidos: Sequence[PartidoFuente]
) -> list[PartidoFuente]:
    return [
        p
        for p in partidos
        if p.torneo == torneo.torneo_fuente
        and p.fase is tanda.fase
        and torneo.desde <= p.fecha <= torneo.hasta
        and {p.local, p.visitante} == cruce.pareja
    ]


def ya_jugado(
    torneo: Torneo, tanda: Tanda, cruce: Cruce, partidos: Sequence[PartidoFuente]
) -> bool:
    """Si ya hay un resultado del cruce, de la fuente o cargado a mano (R1, N9)."""
    return bool(_hallados(torneo, tanda, cruce, partidos)) or any(
        (r.tanda, r.cruce) == (tanda.id, cruce) for r in torneo.resultados
    )


def buscar_resultado(
    torneo: Torneo, tanda: Tanda, cruce: Cruce, partidos: Sequence[PartidoFuente]
) -> PartidoFuente | None:
    """El partido de la fuente que corresponde al cruce, visto desde el local del calendario.

    Se busca por torneo, fase y pareja, no por dia: un postergado conserva su pronostico (R9).

    Raises:
        ResultadosIncoherentesError: si hay mas de uno, o si local y visitante estan cambiados
            en un partido que no es en cancha neutral (N12).
    """
    hallados = _hallados(torneo, tanda, cruce, partidos)
    quien = f"{cruce.local} vs {cruce.visitante} ({torneo.id}, {tanda.id})"
    if len(hallados) > 1:
        raise ResultadosIncoherentesError(f"la fuente trae {len(hallados)} veces {quien}")
    if not hallados:
        return None
    partido = hallados[0]
    if partido.local == cruce.local:
        return partido
    if tanda.sede is not TipoSede.NEUTRAL:
        raise ResultadosIncoherentesError(f"la fuente trae cambiada la localia de {quien}")
    return replace(
        partido,
        local=partido.visitante,
        visitante=partido.local,
        goles_local=partido.goles_visitante,
        goles_visitante=partido.goles_local,
    )


def _marcador_90(
    torneo: Torneo, tanda: Tanda, cruce: Cruce, partidos: Sequence[PartidoFuente]
) -> Marcador | None:
    """El cargado a mano manda, aunque la fuente sea incoherente; en playoffs es el unico que
    dice los 90 minutos (R10). De la fuente toma la hora, si es del mismo dia.
    """
    for r in torneo.resultados:
        if (r.tanda, r.cruce) == (tanda.id, cruce):
            horas = {
                p.hora for p in _hallados(torneo, tanda, cruce, partidos) if p.fecha == r.fecha
            }
            return Marcador(
                fecha=r.fecha,
                hora=horas.pop() if len(horas) == 1 else None,
                goles_local=r.goles_local,
                goles_visitante=r.goles_visitante,
                fuente=r.fuente,
                detalle=r.detalle,
            )
    de_fuente = buscar_resultado(torneo, tanda, cruce, partidos)
    if de_fuente is None or tanda.fase is Fase.ELIMINACION:
        return None
    return Marcador(
        de_fuente.fecha, de_fuente.hora, de_fuente.goles_local, de_fuente.goles_visitante
    )


def _en_termino(publicado: datetime, marcador: Marcador) -> bool:
    """N3: antes del inicio; sin hora, antes de que empiece el dia del partido."""
    hora = marcador.hora if marcador.hora is not None else time()
    return publicado < datetime.combine(marcador.fecha, hora, HORA_ARGENTINA)


def evaluar_tanda(
    torneo: Torneo,
    tanda: Tanda,
    publicada: TandaPublicada,
    partidos: Sequence[PartidoFuente],
    hoy: date,
) -> tuple[PartidoEvaluado, ...]:
    """Estado de cada partido de una tanda publicada, en el orden del calendario.

    Un resultado incoherente no frena a los demas: ese partido queda pendiente con `problema`.

    Raises:
        ValueError: si lo publicado no tiene los mismos partidos que el calendario.
    """
    pronosticos: Mapping[Cruce, Pronostico] = {p.cruce: p for p in publicada.pronosticos}
    if set(pronosticos) | set(publicada.no_publicados) != set(tanda.cruces):
        raise ValueError(
            f"lo publicado para {torneo.id}/{tanda.id} no coincide con el calendario: los partidos "
            "de una tanda publicada no se corrigen, se excluyen con su motivo (N11)"
        )
    exclusiones = {x.cruce: x for x in torneo.excluidos if x.tanda == tanda.id}
    vencida = hoy > tanda.fecha + timedelta(days=DIAS_SIN_RESULTADO)

    evaluados = []
    for cruce in tanda.cruces:
        pronostico = pronosticos.get(cruce)
        if cruce in exclusiones:
            evaluados.append(
                PartidoEvaluado(cruce, Estado.EXCLUIDO, pronostico, exclusion=exclusiones[cruce])
            )
            continue
        try:
            marcador = _marcador_90(torneo, tanda, cruce, partidos)
        except ResultadosIncoherentesError as e:
            evaluados.append(PartidoEvaluado(cruce, Estado.PENDIENTE, pronostico, problema=str(e)))
            continue
        if pronostico is None:
            estado = Estado.NO_PUBLICADO
        elif marcador is None:
            # Un playoff ya jugado espera la carga de sus 90 minutos (R10), no a la fuente.
            falta_cargar = ya_jugado(torneo, tanda, cruce, partidos)
            estado = Estado.SIN_RESULTADO if vencida and not falta_cargar else Estado.PENDIENTE
        elif _en_termino(publicada.publicado, marcador):
            estado = Estado.PUNTUADO
        else:
            estado = Estado.FUERA_DE_TERMINO
        evaluados.append(PartidoEvaluado(cruce, estado, pronostico, marcador))
    return tuple(evaluados)


def resumir(evaluados: Sequence[tuple[PartidoEvaluado, PrediccionWDL]]) -> Resumen | None:
    """Acumulado de los partidos puntuados, cada uno con la referencia historica de su torneo.

    None si todavia no hay ninguno.
    """
    predicciones, historicas, signos = [], [], []
    for evaluado, historica in evaluados:
        if evaluado.estado is Estado.PUNTUADO and evaluado.pronostico and evaluado.marcador:
            predicciones.append(evaluado.pronostico.prediccion)
            historicas.append(historica)
            signos.append(evaluado.marcador.signo)
    if not signos:
        return None

    def puntaje(de: Sequence[PrediccionWDL]) -> PuntajeModelo:
        return PuntajeModelo(
            aciertos=round(accuracy(de, signos) * len(signos)),
            log_loss=log_loss(de, signos),
            brier=brier_score(de, signos),
        )

    return Resumen(
        n_partidos=len(signos),
        modelo=puntaje(predicciones),
        historica=puntaje(historicas),
        aciertos_local=signos.count(RESULTADOS[0]),
    )
