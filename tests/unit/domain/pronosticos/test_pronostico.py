"""Pronostico de una tanda con el modelo de clubes (RF-023: R2, R5)."""

from datetime import date

import pytest

from horizonte_de_gol.domain.entities import (
    Equipo,
    ParametrosCapa1,
    ParametrosEquipoDC,
    TipoSede,
)
from horizonte_de_gol.domain.pronosticos.calendario import Cruce
from horizonte_de_gol.domain.pronosticos.pronostico import DECIMALES, pronosticar

RIVER_BOCA = Cruce("River", "Boca")


@pytest.fixture
def parametros() -> ParametrosCapa1:
    parejo = ParametrosEquipoDC(alpha=0.0, beta=0.0, n_partidos=9, baja_confianza=False)
    return ParametrosCapa1(
        equipos={Equipo("River"): parejo, Equipo("Boca"): parejo},
        intercepto=0.1,
        gamma=0.2,
        rho=-0.05,
        por_defecto=ParametrosEquipoDC(alpha=0.0, beta=0.0, n_partidos=9, baja_confianza=True),
        fecha_referencia=date(2027, 1, 21),
    )


def test_publica_probabilidades_goles_y_marcador_redondeados(parametros: ParametrosCapa1) -> None:
    (p,) = pronosticar(parametros, [RIVER_BOCA], date(2027, 1, 24), TipoSede.LOCAL)
    suma = p.prediccion.p_w + p.prediccion.p_d + p.prediccion.p_l
    assert suma == pytest.approx(1, abs=2 * 10**-DECIMALES)
    assert p.prediccion.p_w > p.prediccion.p_l
    assert p.goles_local == round(p.goles_local, DECIMALES) > p.goles_visitante
    assert p.marcador == (1, 1)
    assert p.pocos_datos == ()


def test_en_neutral_no_hay_ventaja(parametros: ParametrosCapa1) -> None:
    (p,) = pronosticar(parametros, [RIVER_BOCA], date(2027, 6, 6), TipoSede.NEUTRAL)
    assert p.prediccion.p_w == p.prediccion.p_l


def test_un_club_sin_partidos_queda_marcado(parametros: ParametrosCapa1) -> None:
    cruce = Cruce("River", "Deportivo Madryn")
    (p,) = pronosticar(parametros, [cruce], date(2027, 1, 24), TipoSede.LOCAL)
    assert p.pocos_datos == ("Deportivo Madryn",)
