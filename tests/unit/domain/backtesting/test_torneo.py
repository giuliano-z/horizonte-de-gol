"""Backtest de torneo (RF-014 nivel 0+1+2+3, ADR-010)."""

import math
from datetime import date
from itertools import combinations

import pytest

from horizonte_de_gol.domain.backtesting.torneo import evaluar_torneo, recorrido_real
from horizonte_de_gol.domain.entities import (
    CriterioClasificacion,
    CruceEliminatorio,
    DefinicionTorneo,
    Equipo,
    FinalProbable,
    Partido,
    ProbabilidadesEquipo,
    ResultadoTorneo,
    TipoSede,
)

_CRITERIOS = ("puntos", "diferencia_goles", "goles_a_favor", "sorteo")
_GRUPOS = {g: tuple(Equipo(f"{g}{i}") for i in range(1, 4)) for g in "AB"}
_TORNEO = DefinicionTorneo(
    nombre="Chico",
    competicion="Copa Chica",
    fecha_inicio=date(2026, 6, 11),
    grupos=_GRUPOS,
    partidos_grupo=tuple(
        Partido(a, b, date(2026, 6, 12), TipoSede.NEUTRAL)
        for equipos in _GRUPOS.values()
        for a, b in combinations(equipos, 2)
    ),
    criterio=CriterioClasificacion(2, 2, 0, _CRITERIOS),
    criterios_grupo=_CRITERIOS,
    llave=(
        CruceEliminatorio(1, "semis", "1A", "2B"),
        CruceEliminatorio(2, "semis", "1B", "2A"),
        CruceEliminatorio(3, "final", "W1", "W2"),
    ),
)


def _p(local: str, visitante: str, gl: int, gv: int, dia: int) -> Partido:
    return Partido(Equipo(local), Equipo(visitante), date(2026, 7, dia), TipoSede.NEUTRAL, gl, gv)


_REALES = [
    _p("A1", "B2", 2, 0, 1),
    _p("B1", "A2", 1, 1, 2),
    _p("B2", "B1", 3, 1, 4),  # tercer puesto
    _p("A1", "A2", 0, 1, 5),
]
_PENALES = {(date(2026, 7, 2), "B1", "A2"): "A2"}


def test_recorrido_real_con_penales_y_tercer_puesto() -> None:
    real = recorrido_real(_TORNEO, _REALES, _PENALES)
    assert real.campeon == Equipo("A2")
    assert real.finalistas == (Equipo("A1"), Equipo("A2"))
    assert real.clasificados == {Equipo(n) for n in ("A1", "B2", "B1", "A2")}
    assert real.participantes["final"] == {Equipo("A1"), Equipo("A2")}


@pytest.mark.parametrize(
    ("partidos", "penales", "mensaje"),
    [
        (_REALES, {}, "penales"),
        (_REALES[:2], _PENALES, "Faltan partidos de final"),
        ([*_REALES, _p("A1", "B1", 1, 0, 9)], _PENALES, "Sobran"),
        ([_REALES[0], _p("B1", "B1", 1, 0, 2), *_REALES[2:]], _PENALES, "dos veces"),
        (
            [_REALES[0], _REALES[1], _p("A1", "B1", 1, 0, 4), _REALES[3]],
            _PENALES,
            "no encajan",
        ),
        (
            [_REALES[0], _p("B1", "A2", 2, 0, 2), _REALES[3]],
            {},
            "no son los ganadores|Faltan",
        ),
        ([_REALES[0], _REALES[1], _p("A1", "A2", None, None, 5)], _PENALES, "sin resultado"),  # type: ignore[arg-type]
    ],
)
def test_recorrido_que_no_encaja_falla(
    partidos: list[Partido], penales: dict[tuple[date, str, str], str], mensaje: str
) -> None:
    with pytest.raises(ValueError, match=mensaje):
        recorrido_real(_TORNEO, partidos, penales)


def _fila(
    nombre: str, clasifica: float, semis: float, final: float, campeon: float
) -> ProbabilidadesEquipo:
    return ProbabilidadesEquipo(
        equipo=Equipo(nombre),
        grupo=nombre[0],
        p_posicion=(0.5, 0.5, 0.0),
        p_mejor_tercero=0.0,
        p_clasifica=clasifica,
        p_octavos=clasifica,
        p_cuartos=clasifica,
        p_semis=semis,
        p_final=final,
        p_campeon=campeon,
    )


def _resultado(campeon_a2: float) -> ResultadoTorneo:
    filas = (
        _fila("A1", 1.0, 1.0, 0.8, 0.6 - campeon_a2 / 2),
        _fila("A2", 1.0, 1.0, 0.6, campeon_a2),
        _fila("B1", 1.0, 1.0, 0.4, 0.4 - campeon_a2 / 2),
        _fila("B2", 1.0, 1.0, 0.2, 0.0),
        _fila("A3", 0.0, 0.0, 0.0, 0.0),
        _fila("B3", 0.0, 0.0, 0.0, 0.0),
    )
    return ResultadoTorneo(
        torneo="Chico",
        n_simulaciones=1000,
        seed=1,
        equipos=filas,
        finales_frecuentes=(
            FinalProbable(Equipo("A1"), Equipo("B1"), 0.3),
            FinalProbable(Equipo("A1"), Equipo("A2"), 0.25),
        ),
    )


def test_evaluar_torneo() -> None:
    real = recorrido_real(_TORNEO, _REALES, _PENALES)
    ev = evaluar_torneo(_resultado(0.2), real)
    assert ev.p_campeon_real == 0.2
    assert ev.puesto_campeon_real == 3  # A1 0,5 · B1 0,3 · A2 0,2
    assert ev.log_loss_campeon == pytest.approx(-math.log(0.2))
    assert ev.log_loss_campeon_uniforme == pytest.approx(math.log(6))
    assert ev.p_final_real == 0.25
    assert ev.puesto_final_real == 2
    assert ev.brier["p_clasifica"] == 0.0  # acerto exacto quienes clasificaron
    assert ev.brier_referencia["p_campeon"] == pytest.approx((1 / 6) * (5 / 6))
    # A3, B3 y B2 no tenian chance de campeon: aviso de calibracion (RF-014).
    assert ev.sin_chance_de_campeon == (Equipo("A3"), Equipo("B2"), Equipo("B3"))


def test_final_real_fuera_del_top_y_campeon_sin_chance() -> None:
    real = recorrido_real(_TORNEO, _REALES, _PENALES)
    resultado = _resultado(0.0)
    sin_final = ResultadoTorneo(
        torneo="Chico",
        n_simulaciones=1000,
        seed=1,
        equipos=resultado.equipos,
        finales_frecuentes=resultado.finales_frecuentes[:1],
    )
    ev = evaluar_torneo(sin_final, real)
    assert ev.p_final_real is None and ev.puesto_final_real is None
    assert math.isfinite(ev.log_loss_campeon)
    assert Equipo("A2") in ev.sin_chance_de_campeon


def test_campeon_que_no_se_simulo_falla() -> None:
    real = recorrido_real(_TORNEO, _REALES, _PENALES)
    otro = ResultadoTorneo("X", 1, 1, _resultado(0.2).equipos[2:], ())
    with pytest.raises(ValueError, match="no esta en la simulacion"):
        evaluar_torneo(otro, real)
