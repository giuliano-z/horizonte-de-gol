"""Calendario y tanda que toca publicar (RF-023: R1, N1, N9)."""

from dataclasses import replace
from datetime import date

import pytest

from horizonte_de_gol.domain.entities import TipoSede
from horizonte_de_gol.domain.pronosticos.calendario import (
    Cruce,
    Exclusion,
    Tanda,
    Torneo,
    tanda_por_publicar,
)


@pytest.mark.parametrize(
    ("hoy", "esperada"),
    [
        (date(2027, 1, 20), None),
        (date(2027, 1, 21), "fecha-01"),
        (date(2027, 1, 24), "fecha-01"),
        (date(2027, 1, 25), None),
        (date(2027, 1, 28), "fecha-02"),
    ],
)
def test_publica_desde_tres_dias_antes_hasta_el_dia_de_la_fecha(
    torneo: Torneo, hoy: date, esperada: str | None
) -> None:
    tanda = tanda_por_publicar(torneo, frozenset(), hoy)
    assert (tanda.id if tanda else None) == esperada


def test_una_tanda_publicada_no_se_vuelve_a_publicar(torneo: Torneo) -> None:
    assert tanda_por_publicar(torneo, frozenset({"fecha-01"}), date(2027, 1, 22)) is None


def test_con_dos_tandas_en_la_ventana_salen_de_a_una_y_en_orden(torneo: Torneo) -> None:
    primera, segunda, final = torneo.tandas
    entre_semana = replace(
        torneo, tandas=(primera, replace(segunda, fecha=date(2027, 1, 25)), final)
    )
    hoy = date(2027, 1, 23)
    una = tanda_por_publicar(entre_semana, frozenset(), hoy)
    otra = tanda_por_publicar(entre_semana, frozenset({"fecha-01"}), hoy)
    assert una is not None
    assert otra is not None
    assert (una.id, otra.id) == ("fecha-01", "fecha-02")


def test_la_misma_pareja_puede_repetirse_en_otra_fase_pero_no_en_la_misma(torneo: Torneo) -> None:
    primera, segunda, final = torneo.tandas  # River-Boca ya esta en zonas y en la final
    repetida = replace(segunda, cruces=(Cruce("Boca", "River"),))
    with pytest.raises(ValueError, match="repite una pareja en la fase zonas"):
        replace(torneo, tandas=(primera, repetida, final))


def test_rechaza_calendarios_incoherentes(torneo: Torneo) -> None:
    primera, segunda, final = torneo.tandas
    with pytest.raises(ValueError, match="repite el id"):
        replace(torneo, tandas=(primera, replace(segunda, id="fecha-01"), final))
    with pytest.raises(ValueError, match="en orden"):
        replace(torneo, tandas=(segunda, primera, final))
    with pytest.raises(ValueError, match="fuera de"):
        replace(torneo, hasta=date(2027, 5, 1))
    ajena = Exclusion("fecha-01", Cruce("Boca", "River"), "suspendido", "https://afa.com.ar")
    with pytest.raises(ValueError, match="no estan en el calendario"):
        replace(torneo, excluidos=(ajena,))
    propia = replace(ajena, cruce=Cruce("River", "Boca"))
    with pytest.raises(ValueError, match="dos veces"):
        replace(torneo, excluidos=(propia, propia))


def test_rechaza_tandas_incoherentes(torneo: Torneo) -> None:
    tanda: Tanda = torneo.tandas[0]
    with pytest.raises(ValueError, match="no tiene partidos"):
        replace(tanda, cruces=())
    with pytest.raises(ValueError, match="repite clubes"):
        replace(tanda, cruces=(Cruce("River", "Boca"), Cruce("River", "Racing")))
    with pytest.raises(ValueError, match="local o neutral"):
        replace(tanda, sede=TipoSede.VISITANTE)
