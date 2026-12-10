"""Factores de Capa 2: forma (RF-005), H2H (RF-006), descanso (RF-007), plantel (RF-008)."""

import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa2, Equipo
from horizonte_de_gol.domain.layers.capa2_factores.descanso import FactorDescanso
from horizonte_de_gol.domain.layers.capa2_factores.forma import FactorForma, forma_de
from horizonte_de_gol.domain.layers.capa2_factores.h2h import FactorH2H
from horizonte_de_gol.domain.layers.capa2_factores.plantel import FactorPlantel

from .conftest import contexto, jugado

_CFG = ConfiguracionCapa2()


class TestForma:
    def test_cinco_victorias_dan_forma_uno_y_delta_positivo(self) -> None:
        victorias = tuple(jugado("A", f"R{i}", 2, 0, 50 - i) for i in range(5))
        assert forma_de(Equipo("A"), victorias, 5) == pytest.approx(1.0)
        delta = FactorForma(_CFG, 0.4).calcular_delta(contexto(historico_local=victorias))
        assert delta.delta_w > 0 and delta.delta_l < 0
        assert delta.aplicado

    def test_sin_partidos_previos_es_neutra(self) -> None:
        assert forma_de(Equipo("A"), (), 5) == 0.0
        delta = FactorForma(_CFG, 0.4).calcular_delta(contexto())
        assert delta.delta_w == 0.0 and delta.delta_l == 0.0

    def test_resultado_se_lee_desde_el_lado_del_equipo(self) -> None:
        """A gano jugando de visitante: cuenta como victoria de A."""
        assert forma_de(Equipo("A"), (jugado("R", "A", 0, 3, 10),), 5) == 1.0

    def test_lo_reciente_pesa_mas(self) -> None:
        """Pierde los 2 viejos y gana los 3 recientes: pesos 1..5 -> (-1-2+3+4+5)/15."""
        partidos = (
            jugado("A", "R", 0, 1, 50),
            jugado("A", "R", 0, 1, 40),
            jugado("A", "R", 1, 0, 30),
            jugado("A", "R", 1, 0, 20),
            jugado("A", "R", 1, 0, 10),
        )
        assert forma_de(Equipo("A"), partidos, 5) == pytest.approx(9 / 15)

    def test_solo_cuenta_los_ultimos_n(self) -> None:
        viejos = tuple(jugado("A", "R", 0, 3, 100 + i) for i in range(10))
        recientes = tuple(jugado("A", "R", 3, 0, 10 - i) for i in range(5))
        assert forma_de(Equipo("A"), viejos + recientes, 5) == pytest.approx(1.0)

    def test_valor_es_la_diferencia_entre_equipos(self) -> None:
        a = (jugado("A", "R", 1, 0, 5),)
        b = (jugado("B", "R", 0, 1, 5),)
        assert (
            FactorForma(_CFG, 1.0).valor(contexto(historico_local=a, historico_visitante=b)) == 2.0
        )


class TestH2H:
    def test_dos_o_menos_cruces_da_cero(self) -> None:
        cruces = (jugado("A", "B", 3, 0, 30), jugado("B", "A", 0, 2, 20))
        delta = FactorH2H(_CFG, 0.5).calcular_delta(contexto(historico_h2h=cruces))
        assert delta.delta_w == 0.0 and delta.delta_l == 0.0

    def test_seis_de_ocho_favorece_al_local(self) -> None:
        cruces = (
            *(jugado("A", "B", 1, 0, 100 - i) for i in range(6)),
            jugado("B", "A", 1, 0, 20),
            jugado("A", "B", 1, 1, 10),
        )
        factor = FactorH2H(_CFG, 0.5)
        assert factor.valor(contexto(historico_h2h=cruces)) == pytest.approx((6 - 1) / 8)
        assert factor.calcular_delta(contexto(historico_h2h=cruces)).delta_w > 0

    def test_cambiar_de_lado_invierte_el_signo(self) -> None:
        cruces = tuple(jugado("A", "B", 2, 0, 50 - i) for i in range(4))
        factor = FactorH2H(_CFG, 1.0)
        assert factor.valor(contexto("A", "B", historico_h2h=cruces)) == 1.0
        assert factor.valor(contexto("B", "A", historico_h2h=cruces)) == -1.0

    def test_usa_como_maximo_los_ultimos_m(self) -> None:
        viejos = tuple(jugado("A", "B", 0, 1, 200 + i) for i in range(10))
        recientes = tuple(jugado("A", "B", 1, 0, 20 - i) for i in range(10))
        assert FactorH2H(_CFG, 1.0).valor(contexto(historico_h2h=viejos + recientes)) == 1.0


class TestDescanso:
    @staticmethod
    def _ctx(dias_local: int | None, dias_visitante: int | None):  # type: ignore[no-untyped-def]
        local = (jugado("A", "R", 1, 0, dias_local),) if dias_local is not None else ()
        visit = (jugado("B", "R", 1, 0, dias_visitante),) if dias_visitante is not None else ()
        return contexto(historico_local=local, historico_visitante=visit)

    def test_seis_contra_dos_favorece_al_mas_descansado(self) -> None:
        factor = FactorDescanso(_CFG, 0.7)
        assert factor.valor(self._ctx(6, 2)) == pytest.approx(4 / 7)
        assert factor.calcular_delta(self._ctx(6, 2)).delta_w == pytest.approx(0.7 * 4 / 7)

    def test_igual_descanso_da_cero(self) -> None:
        assert FactorDescanso(_CFG, 0.7).valor(self._ctx(4, 4)) == 0.0

    def test_mas_de_siete_dias_de_diferencia_queda_en_el_techo(self) -> None:
        factor = FactorDescanso(_CFG, 1.0)
        assert factor.valor(self._ctx(10, 1)) == factor.valor(self._ctx(8, 1)) == 1.0
        assert factor.valor(self._ctx(1, 10)) == -1.0

    def test_meses_sin_jugar_no_es_ventaja(self) -> None:
        """ADR-008: 30 contra 120 dias de descanso es lo mismo (tope de 10 dias por equipo)."""
        assert FactorDescanso(_CFG, 1.0).valor(self._ctx(30, 120)) == 0.0

    def test_sin_partido_previo_es_neutro(self) -> None:
        assert FactorDescanso(_CFG, 1.0).valor(self._ctx(None, 3)) == 0.0


def test_plantel_no_se_aplica_sin_fuente() -> None:
    delta = FactorPlantel(_CFG, 1.0).calcular_delta(contexto())
    assert not delta.aplicado
    assert delta.delta_w == 0.0 and delta.delta_l == 0.0
