"""Estados y puntaje (RF-024: R8 a R11, N3, N6, N9, N11, N12)."""

from dataclasses import replace
from datetime import UTC, date, datetime, time
from math import log

import pytest

from horizonte_de_gol.domain.entities import PrediccionWDL
from horizonte_de_gol.domain.pronosticos.calendario import (
    Cruce,
    Exclusion,
    Fase,
    ResultadoCargado,
    Torneo,
)
from horizonte_de_gol.domain.pronosticos.pronostico import Pronostico, TandaPublicada
from horizonte_de_gol.domain.pronosticos.puntaje import (
    Estado,
    PartidoEvaluado,
    PartidoFuente,
    ResultadosIncoherentesError,
    buscar_resultado,
    evaluar_tanda,
    resumir,
    ya_jugado,
)

RIVER_BOCA = Cruce("River", "Boca")
RACING_HURACAN = Cruce("Racing", "Huracan")
JUEVES = datetime(2027, 1, 21, 15, tzinfo=UTC)
LUNES = date(2027, 1, 25)
FUENTE = "https://www.afa.com.ar/acta"


def _pronostico(cruce: Cruce, w: float = 0.5, d: float = 0.3, l: float = 0.2) -> Pronostico:  # noqa: E741
    return Pronostico(cruce, PrediccionWDL(w, d, l), 1.4, 0.9, (1, 0), ())


def _publicada(
    *cruces: Cruce, tanda: str = "fecha-01", cuando: datetime = JUEVES, sin: tuple[Cruce, ...] = ()
) -> TandaPublicada:
    return TandaPublicada(
        "apertura-2027", tanda, cuando, tuple(_pronostico(c) for c in cruces), sin
    )


def _jugado(
    cruce: Cruce,
    goles: tuple[int, int],
    fecha: date = date(2027, 1, 24),
    hora: time | None = time(17),
    fase: Fase = Fase.ZONAS,
) -> PartidoFuente:
    torneo = "Primera Division - Apertura"
    return PartidoFuente(torneo, fase, fecha, hora, cruce.local, cruce.visitante, *goles)


def _primero(
    torneo: Torneo,
    *partidos: PartidoFuente,
    hoy: date = LUNES,
    cuando: datetime = JUEVES,
) -> PartidoEvaluado:
    """River-Boca de la fecha 1."""
    publicada = _publicada(RIVER_BOCA, RACING_HURACAN, cuando=cuando)
    return evaluar_tanda(torneo, torneo.tandas[0], publicada, partidos, hoy)[0]


def test_puntua_lo_jugado_y_deja_pendiente_lo_demas(torneo: Torneo) -> None:
    publicada = _publicada(RIVER_BOCA, RACING_HURACAN)
    river, racing = evaluar_tanda(
        torneo, torneo.tandas[0], publicada, [_jugado(RIVER_BOCA, (2, 1))], LUNES
    )
    assert (river.estado, river.acierto) == (Estado.PUNTUADO, True)
    assert (racing.estado, racing.acierto, racing.marcador) == (Estado.PENDIENTE, None, None)


@pytest.mark.parametrize(("goles", "acierto"), [((1, 0), True), ((1, 1), False), ((0, 1), False)])
def test_acierta_si_paso_el_resultado_mas_probable(
    torneo: Torneo, goles: tuple[int, int], acierto: bool
) -> None:
    assert _primero(torneo, _jugado(RIVER_BOCA, goles)).acierto is acierto


def test_un_postergado_conserva_su_pronostico(torneo: Torneo) -> None:
    en_marzo = _jugado(RIVER_BOCA, (0, 0), fecha=date(2027, 3, 10))
    assert _primero(torneo, hoy=date(2027, 1, 31)).estado is Estado.PENDIENTE
    assert _primero(torneo, hoy=date(2027, 2, 1)).estado is Estado.SIN_RESULTADO
    assert _primero(torneo, en_marzo, hoy=date(2027, 3, 11)).estado is Estado.PUNTUADO


@pytest.mark.parametrize(
    ("hora", "cuando", "estado"),
    [
        # 17:00 en Argentina son las 20:00 UTC
        (time(17), datetime(2027, 1, 24, 19, 59, tzinfo=UTC), Estado.PUNTUADO),
        (time(17), datetime(2027, 1, 24, 20, 0, tzinfo=UTC), Estado.FUERA_DE_TERMINO),
        # Sin hora: antes de las 00:00 argentinas del dia del partido
        (None, datetime(2027, 1, 24, 2, 59, tzinfo=UTC), Estado.PUNTUADO),
        (None, datetime(2027, 1, 24, 3, 0, tzinfo=UTC), Estado.FUERA_DE_TERMINO),
    ],
)
def test_solo_cuenta_lo_publicado_antes_del_inicio(
    torneo: Torneo, hora: time | None, cuando: datetime, estado: Estado
) -> None:
    evaluado = _primero(torneo, _jugado(RIVER_BOCA, (1, 0), hora=hora), cuando=cuando)
    assert evaluado.estado is estado


def test_no_toma_partidos_de_otro_torneo_fase_o_ventana(torneo: Torneo) -> None:
    bueno = _jugado(RIVER_BOCA, (1, 0))
    ajenos = [
        replace(bueno, torneo="Primera Division - Clausura"),
        replace(bueno, fase=Fase.ELIMINACION),
        replace(bueno, fecha=date(2026, 2, 1)),
    ]
    assert _primero(torneo, *ajenos).estado is Estado.PENDIENTE


def test_playoff_espera_los_90_minutos_cargados_a_mano(torneo: Torneo) -> None:
    final = torneo.tandas[2]
    publicada = _publicada(RIVER_BOCA, tanda="final", cuando=datetime(2027, 6, 3, tzinfo=UTC))
    # La fuente dice 2-1 con el alargue y los nombres al reves, por ser neutral.
    fuente = [_jugado(Cruce("Boca", "River"), (1, 2), date(2027, 6, 6), fase=Fase.ELIMINACION)]
    (antes,) = evaluar_tanda(torneo, final, publicada, fuente, date(2027, 7, 1))
    assert (antes.estado, antes.marcador) == (Estado.PENDIENTE, None)

    cargado = ResultadoCargado(
        "final", RIVER_BOCA, date(2027, 6, 6), 1, 1, FUENTE, "River 2-1 en el alargue"
    )
    con_carga = replace(torneo, resultados=(cargado,))
    (despues,) = evaluar_tanda(con_carga, final, publicada, fuente, date(2027, 7, 1))
    assert despues.estado is Estado.PUNTUADO
    assert despues.marcador is not None
    assert (despues.marcador.signo, despues.marcador.hora) == ("D", time(17))
    assert (despues.marcador.fuente, despues.acierto) == (FUENTE, False)


def test_carga_manual_sin_la_fuente(torneo: Torneo) -> None:
    """Plan C: si la fuente no trae el torneo, alcanza con lo cargado por PR."""
    cargado = ResultadoCargado("fecha-01", RIVER_BOCA, date(2027, 1, 24), 1, 0, FUENTE)
    con_carga = replace(torneo, resultados=(cargado,))
    assert _primero(con_carga).estado is Estado.PUNTUADO
    assert ya_jugado(con_carga, torneo.tandas[0], RIVER_BOCA, [])
    assert not ya_jugado(con_carga, torneo.tandas[0], RACING_HURACAN, [])


def test_en_neutral_se_reordena_una_pareja_invertida(torneo: Torneo) -> None:
    al_reves = _jugado(Cruce("Boca", "River"), (3, 0), date(2027, 6, 6), fase=Fase.ELIMINACION)
    hallado = buscar_resultado(torneo, torneo.tandas[2], RIVER_BOCA, [al_reves])
    assert hallado is not None
    assert (hallado.local, hallado.goles_local, hallado.goles_visitante) == ("River", 0, 3)


def test_un_resultado_incoherente_no_frena_a_los_demas(torneo: Torneo) -> None:
    invertido = _jugado(Cruce("Boca", "River"), (3, 0))
    with pytest.raises(ResultadosIncoherentesError, match="localia"):
        buscar_resultado(torneo, torneo.tandas[0], RIVER_BOCA, [invertido])
    repetido = _jugado(RIVER_BOCA, (1, 0))
    with pytest.raises(ResultadosIncoherentesError, match="2 veces"):
        buscar_resultado(torneo, torneo.tandas[0], RIVER_BOCA, [repetido, repetido])

    river, racing = evaluar_tanda(
        torneo,
        torneo.tandas[0],
        _publicada(RIVER_BOCA, RACING_HURACAN),
        [invertido, _jugado(RACING_HURACAN, (1, 0))],
        LUNES,
    )
    assert river.estado is Estado.PENDIENTE
    assert river.problema is not None
    assert racing.estado is Estado.PUNTUADO


def test_el_resultado_cargado_a_mano_destraba_una_fuente_incoherente(torneo: Torneo) -> None:
    cargado = ResultadoCargado("fecha-01", RIVER_BOCA, date(2027, 1, 24), 1, 0, FUENTE)
    con_carga = replace(torneo, resultados=(cargado,))
    evaluado = _primero(con_carga, _jugado(Cruce("Boca", "River"), (3, 0)))
    assert (evaluado.estado, evaluado.problema) == (Estado.PUNTUADO, None)
    assert evaluado.marcador is not None
    assert (evaluado.marcador.goles_local, evaluado.marcador.hora) == (1, time(17))


def test_excluido_y_no_publicado_no_puntuan(torneo: Torneo) -> None:
    exclusion = Exclusion("fecha-01", RIVER_BOCA, "definido por escritorio", FUENTE)
    con_exclusion = replace(torneo, excluidos=(exclusion,))
    publicada = _publicada(RIVER_BOCA, sin=(RACING_HURACAN,))
    jugados = [_jugado(RIVER_BOCA, (3, 0)), _jugado(RACING_HURACAN, (1, 0))]
    river, racing = evaluar_tanda(con_exclusion, torneo.tandas[0], publicada, jugados, LUNES)
    assert (river.estado, river.exclusion) == (Estado.EXCLUIDO, exclusion)
    assert (racing.estado, racing.pronostico) == (Estado.NO_PUBLICADO, None)
    historica = torneo.referencia_historica
    assert resumir([(river, historica), (racing, historica)]) is None


def test_lo_publicado_tiene_que_coincidir_con_el_calendario(torneo: Torneo) -> None:
    with pytest.raises(ValueError, match="no coincide con el calendario"):
        evaluar_tanda(torneo, torneo.tandas[0], _publicada(RIVER_BOCA), [], LUNES)


def test_resumen_del_modelo_y_las_referencias_sobre_los_mismos_partidos(torneo: Torneo) -> None:
    jugados = [_jugado(RIVER_BOCA, (2, 0)), _jugado(RACING_HURACAN, (1, 1))]
    evaluados = evaluar_tanda(
        torneo, torneo.tandas[0], _publicada(RIVER_BOCA, RACING_HURACAN), jugados, LUNES
    )
    resumen = resumir([(e, torneo.referencia_historica) for e in evaluados])
    assert resumen is not None
    assert (resumen.n_partidos, resumen.modelo.aciertos) == (2, 1)
    assert (resumen.historica.aciertos, resumen.aciertos_local) == (1, 1)
    assert resumen.modelo.log_loss == pytest.approx(-(log(0.5) + log(0.3)) / 2)
    assert resumen.historica.log_loss == pytest.approx(-(log(0.43) + log(0.31)) / 2)
