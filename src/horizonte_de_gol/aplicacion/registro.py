"""Casos de uso del registro publico: ingerir, publicar, puntuar y verificar (RF-023, RF-024)."""

import tempfile
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from horizonte_de_gol.aplicacion.errores import ErrorDeAplicacion
from horizonte_de_gol.domain.entities import ConfiguracionPipeline, ParametrosCapa1
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.domain.layers.capa1_dixon_coles.estimador import EstimadorDixonColes
from horizonte_de_gol.domain.pronosticos.calendario import Tanda, Torneo, tanda_por_publicar
from horizonte_de_gol.domain.pronosticos.pronostico import TandaPublicada, pronosticar
from horizonte_de_gol.domain.pronosticos.puntaje import (
    DIAS_SIN_RESULTADO,
    HORA_ARGENTINA,
    PartidoEvaluado,
    PartidoFuente,
    evaluar_tanda,
    resumir,
    ya_jugado,
)
from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion
from horizonte_de_gol.infrastructure.data_loaders.futbol_argentino import (
    cargar_partidos_fuente,
    importar_futbol_argentino,
)
from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
from horizonte_de_gol.infrastructure.persistence.historial_store import (
    ExclusionH,
    HistorialH,
    PartidoH,
    PronosticoH,
    PuntajeH,
    ResultadoH,
    ResumenH,
    TandaH,
    TorneoH,
)
from horizonte_de_gol.infrastructure.persistence.registro_store import (
    ArchivoTanda,
    OrigenModelo,
    escribir_json,
    escribir_tanda,
    huella,
    leer_tandas,
)

DATASET = Path("datos/argentina.csv")
HISTORIAL = Path("historial.json")


def ingerir(raiz: Path, origen: Path, total_aceptado: int | None) -> tuple[int, int]:
    """Actualiza el dataset del registro (R7). Devuelve (partidos antes, partidos ahora).

    `total_aceptado` deja pasar una baja legitima: solo la que termina en ese total exacto (N4).

    Raises:
        ErrorDeAplicacion: si el origen falta, es invalido o trae menos partidos que antes. El
            dataset anterior queda intacto (N4, N5).
    """
    destino = raiz / DATASET
    antes = len(cargar_partidos_fuente(destino)) if destino.exists() else 0
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destino.parent) as carpeta:
        nuevo = Path(carpeta) / destino.name
        try:
            ahora = len(importar_futbol_argentino(origen, nuevo).partidos)
        except (FileNotFoundError, ValueError) as e:  # incluye un CSV vacio
            raise ErrorDeAplicacion(f"no se actualizan los resultados: {e}") from e
        if ahora < antes and ahora != total_aceptado:
            raise ErrorDeAplicacion(
                f"no se actualizan los resultados: la fuente trae {ahora} partidos y habia {antes}"
            )
        nuevo.replace(destino)
    return antes, ahora


def estimar_parametros(
    dataset: Path, config: ConfiguracionPipeline, corte: date
) -> tuple[ParametrosCapa1, date]:
    """Modelo de clubes nivel 0+1 con lo anterior a `corte` (R4), y el ultimo dia usado."""
    jugados = cargar_partidos_jugados(dataset)
    previos = jugados[jugados["fecha"] < corte]
    if previos.empty:
        raise ErrorDeAplicacion(f"'{dataset}' no tiene partidos anteriores a {corte}")
    ratings = EstimadorElo(config.capa0).estimar(previos)
    parametros, _ = EstimadorDixonColes(
        config.capa1, ratings, config.capa0.rating_inicial, corte
    ).estimar(previos)
    return parametros, previos["fecha"].max()


def publicar(
    raiz: Path, torneos: Sequence[Torneo], config: Path, ahora: datetime, codigo: str, corrida: str
) -> Path | None:
    """Escribe la tanda que toca, o None si no hay ninguna (R1 a R6).

    Raises:
        ErrorDeAplicacion: si la config cambio respecto de la que fija el torneo (R4).
        RegistroInvalidoError: si el registro existente no es valido.
    """
    if not (raiz / DATASET).exists():
        raise ErrorDeAplicacion(f"falta '{raiz / DATASET}': primero hay que ingerir los resultados")
    previos = leer_tandas(raiz)
    if previos and ahora <= previos[-1].contenido.publicado:
        raise ErrorDeAplicacion(f"{ahora.isoformat()} es anterior a la ultima tanda publicada")
    hoy = ahora.astimezone(HORA_ARGENTINA).date()
    for torneo in torneos:
        publicadas = frozenset(
            a.contenido.tanda for a in previos if a.contenido.torneo == torneo.id
        )
        tanda = tanda_por_publicar(torneo, publicadas, hoy)
        if tanda is not None:
            break
    else:
        return None
    if huella(config) != torneo.config_sha256:
        raise ErrorDeAplicacion(
            f"'{config}' cambio y la config queda congelada durante '{torneo.id}' (R4)"
        )
    partidos = cargar_partidos_fuente(raiz / DATASET)
    parametros, datos_hasta = estimar_parametros(raiz / DATASET, cargar_configuracion(config), hoy)
    jugados = tuple(c for c in tanda.cruces if ya_jugado(torneo, tanda, c, partidos))
    por_jugar = [c for c in tanda.cruces if c not in jugados]
    contenido = TandaPublicada(
        torneo=torneo.id,
        tanda=tanda.id,
        publicado=ahora,
        pronosticos=pronosticar(parametros, por_jugar, tanda.fecha, tanda.sede),
        no_publicados=jugados,
    )
    origen = OrigenModelo(
        codigo=codigo,
        config_sha256=torneo.config_sha256,
        dataset_sha256=huella(raiz / DATASET),
        corte=hoy,
        datos_hasta=datos_hasta,
        corrida=corrida,
    )
    return escribir_tanda(raiz, previos, torneo, tanda, contenido, origen)


@dataclass(frozen=True)
class ResultadoPuntaje:
    historial: HistorialH
    avisos: tuple[str, ...]
    """No frenan nada (N8)."""
    problemas: tuple[str, ...]
    """Resultados que no se pudieron leer: la corrida termina en error despues de publicar."""


def _partido(e: PartidoEvaluado) -> PartidoH:
    p, m, x = e.pronostico, e.marcador, e.exclusion
    return PartidoH(
        local=e.cruce.local,
        visitante=e.cruce.visitante,
        estado=e.estado,
        pronostico=PronosticoH(
            p_local=p.prediccion.p_w,
            p_empate=p.prediccion.p_d,
            p_visitante=p.prediccion.p_l,
            goles_local=p.goles_local,
            goles_visitante=p.goles_visitante,
            marcador=p.marcador,
            pocos_datos=list(p.pocos_datos),
        )
        if p
        else None,
        resultado=ResultadoH(
            fecha=m.fecha,
            goles_local=m.goles_local,
            goles_visitante=m.goles_visitante,
            detalle=m.detalle,
            fuente=m.fuente,
        )
        if m
        else None,
        acierto=e.acierto,
        exclusion=ExclusionH(motivo=x.motivo, fuente=x.fuente) if x else None,
    )


def _tanda(
    tanda: Tanda, archivo: ArchivoTanda | None, evaluados: Sequence[PartidoEvaluado], hoy: date
) -> TandaH:
    if archivo is None:
        # N9: si paso su fecha ya no se publica mas.
        estado = "no_publicada" if tanda.fecha < hoy else "por_publicar"
        return TandaH.model_validate(
            {
                "id": tanda.id,
                "nombre": tanda.nombre,
                "fecha": tanda.fecha,
                "neutral": tanda.sede.value == "neutral",
                "estado": estado,
                "publicado": None,
                "archivo": None,
                "datos_hasta": None,
                "partidos": [],
            }
        )
    return TandaH(
        id=tanda.id,
        nombre=tanda.nombre,
        fecha=tanda.fecha,
        neutral=tanda.sede.value == "neutral",
        estado="publicada",
        publicado=archivo.contenido.publicado,
        archivo=archivo.ruta.as_posix(),
        datos_hasta=archivo.datos_hasta,
        partidos=[_partido(e) for e in evaluados],
    )


def puntuar(raiz: Path, torneos: Sequence[Torneo], hoy: date) -> ResultadoPuntaje:
    """Recalcula el historial completo desde los pronosticos y los resultados (R8 a R11).

    Raises:
        RegistroInvalidoError: si el registro no es valido.
        ErrorDeAplicacion: si hay tandas publicadas que no estan en ningun calendario.
    """
    archivos = {(a.contenido.torneo, a.contenido.tanda): a for a in leer_tandas(raiz)}
    if huerfanas := sorted(archivos.keys() - {(t.id, x.id) for t in torneos for x in t.tandas}):
        raise ErrorDeAplicacion(f"tandas publicadas sin calendario: {huerfanas}")
    partidos: tuple[PartidoFuente, ...] = cargar_partidos_fuente(raiz / DATASET)
    avisos, puntuables, salida = [], [], []
    problemas: list[str] = []
    for torneo in torneos:
        tandas = []
        for tanda in torneo.tandas:
            archivo = archivos.get((torneo.id, tanda.id))
            evaluados: tuple[PartidoEvaluado, ...] = ()
            if archivo is not None:
                evaluados = evaluar_tanda(torneo, tanda, archivo.contenido, partidos, hoy)
                puntuables += [(e, torneo.referencia_historica) for e in evaluados]
                problemas += [e.problema for e in evaluados if e.problema]
                vencida = hoy > tanda.fecha + timedelta(days=DIAS_SIN_RESULTADO)
                if vencida and not any(ya_jugado(torneo, tanda, c, partidos) for c in tanda.cruces):
                    avisos.append(
                        f"{torneo.nombre}, {tanda.nombre}: a {DIAS_SIN_RESULTADO} dias de su "
                        "fecha no hay ningun resultado"
                    )
            tandas.append(_tanda(tanda, archivo, evaluados, hoy))
        salida.append(TorneoH(id=torneo.id, nombre=torneo.nombre, tandas=tandas))
    r = resumir(puntuables)
    resumen = (
        ResumenH(
            n_partidos=r.n_partidos,
            modelo=PuntajeH(**asdict(r.modelo)),
            historica=PuntajeH(**asdict(r.historica)),
            aciertos_local=r.aciertos_local,
        )
        if r
        else None
    )
    return ResultadoPuntaje(
        historial=HistorialH(esquema=1, resumen=resumen, torneos=salida),
        avisos=tuple(avisos),
        problemas=tuple(problemas),
    )


def guardar_historial(raiz: Path, historial: HistorialH) -> None:
    escribir_json(raiz / HISTORIAL, historial.model_dump(mode="json"))
