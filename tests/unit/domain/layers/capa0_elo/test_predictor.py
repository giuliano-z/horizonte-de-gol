"""Tests unitarios del predictor Elo + Davidson (RF-002)."""

from datetime import date
from typing import Literal, cast

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from horizonte_de_gol.domain.entities import ContextoPrediccion, Equipo, ParametrosCapa0, Partido
from horizonte_de_gol.domain.entities.partido import TipoSede as TipoSedeEnum
from horizonte_de_gol.domain.interfaces import CapaPredictiva
from horizonte_de_gol.domain.layers.capa0_elo.predictor import (
    Capa0Predictor,
    predecir,
    predecir_con_diagnostico,
    ventaja_por_sede,
)

# Estrategias Hypothesis
_ratings = st.floats(min_value=1.0, max_value=3000.0, allow_nan=False, allow_infinity=False)
_d_valido = st.floats(min_value=0.001, max_value=0.999, allow_nan=False, allow_infinity=False)
TipoSede = Literal["local-visitante", "neutral"]
_sedes: st.SearchStrategy[TipoSede] = st.sampled_from(["local-visitante", "neutral"])


def _v(sede: TipoSede) -> float:
    """Ventaja Elo del equipo listado primero segun la sede (config por defecto: +100)."""
    return 100.0 if sede == "local-visitante" else 0.0


class TestPredictorElo:
    """Suite de 15 tests para Capa0Predictor (RF-002)."""

    # ── Tests basicos ──────────────────────────────────────────────

    def test_equipos_iguales_neutral_da_simetria(self) -> None:
        """Ratings iguales en sede neutral: P_A == P_B, P_D == d."""
        pred = predecir(1500.0, 1500.0, ventaja=_v("neutral"), d=0.3)
        assert pred.p_w == pytest.approx(pred.p_l, rel=1e-6)
        assert pred.p_d == pytest.approx(0.3, abs=0.01)

    def test_equipos_iguales_local_visitante(self) -> None:
        """Ratings iguales con sede local-visitante: P_A > P_B."""
        pred = predecir(1500.0, 1500.0, ventaja=_v("local-visitante"), d=0.3)
        assert pred.p_w > pred.p_l

    def test_diferencia_400_elo_con_d_cero(self) -> None:
        """d=0, diferencia 400 Elo: P_A ≈ 10/11 (Elo puro)."""
        pred = predecir(1500.0, 1100.0, ventaja=_v("neutral"), d=0.001)  # d ~ 0
        # E_A = 1/(1+10^(-400/400)) = 1/(1+0.1) = 10/11 ≈ 0.909
        assert pred.p_w == pytest.approx(10.0 / 11.0, abs=0.01)
        assert pred.p_d == pytest.approx(0.0, abs=0.01)

    def test_ventaja_local_equivale_a_100_elo(self) -> None:
        """Ratings iguales con A local == neutral con +100 a rating de A."""
        pred_local = predecir(1500.0, 1500.0, ventaja=_v("local-visitante"), d=0.3)
        pred_neutral = predecir(1600.0, 1500.0, ventaja=_v("neutral"), d=0.3)
        assert pred_local.p_w == pytest.approx(pred_neutral.p_w, rel=1e-6)
        assert pred_local.p_l == pytest.approx(pred_neutral.p_l, rel=1e-6)

    def test_sede_neutral_no_aplica_ajuste(self) -> None:
        """Mismos ratings en neutral: P_A == P_B."""
        pred = predecir(1800.0, 1800.0, ventaja=_v("neutral"), d=0.25)
        assert pred.p_w == pytest.approx(pred.p_l, rel=1e-6)

    def test_suma_probabilidades_es_uno(self) -> None:
        """Barrido deterministico: suma siempre 1.0."""
        for r_a in [800, 1200, 1500, 1800, 2200]:
            for r_b in [800, 1200, 1500, 1800, 2200]:
                for sede in cast(list[TipoSede], ["local-visitante", "neutral"]):
                    for d in [0.05, 0.15, 0.30, 0.50, 0.80]:
                        pred = predecir(float(r_a), float(r_b), ventaja=_v(sede), d=d)
                        assert abs(pred.p_w + pred.p_d + pred.p_l - 1.0) < 1e-6

    def test_probabilidades_no_negativas(self) -> None:
        """Todas las probabilidades son >= 0."""
        for r_a in [800, 1500, 2400]:
            for r_b in [800, 1500, 2400]:
                for sede in cast(list[TipoSede], ["local-visitante", "neutral"]):
                    for d in [0.01, 0.30, 0.99]:
                        pred = predecir(float(r_a), float(r_b), ventaja=_v(sede), d=d)
                        assert pred.p_w >= 0.0
                        assert pred.p_d >= 0.0
                        assert pred.p_l >= 0.0

    # ── Tests property-based (Hypothesis) ──────────────────────────

    @given(r_a=_ratings, r_b=_ratings, d=_d_valido, sede=_sedes)
    @settings(max_examples=200)
    def test_property_suma_uno(self, r_a: float, r_b: float, d: float, sede: TipoSede) -> None:
        """Post-renormalizacion la suma esta a < 1e-6 de 1.0."""
        pred = predecir(r_a, r_b, ventaja=_v(sede), d=d)
        assert abs(pred.p_w + pred.p_d + pred.p_l - 1.0) < 1e-6

    @given(r_a=_ratings, r_b=_ratings, d=_d_valido)
    @settings(max_examples=100)
    def test_property_simetria_neutral(self, r_a: float, r_b: float, d: float) -> None:
        """En sede neutral, intercambiar A/B intercambia P_local/P_visitante."""
        pred_ab = predecir(r_a, r_b, ventaja=_v("neutral"), d=d)
        pred_ba = predecir(r_b, r_a, ventaja=_v("neutral"), d=d)
        assert pred_ab.p_w == pytest.approx(pred_ba.p_l, rel=1e-6)
        assert pred_ab.p_l == pytest.approx(pred_ba.p_w, rel=1e-6)
        assert pred_ab.p_d == pytest.approx(pred_ba.p_d, rel=1e-6)

    @given(r_a=_ratings, r_b=_ratings, d=_d_valido, sede=_sedes)
    @settings(max_examples=100)
    def test_property_monotonia_en_rating(
        self, r_a: float, r_b: float, d: float, sede: TipoSede
    ) -> None:
        """Subir rating_a no baja P_local."""
        pred_base = predecir(r_a, r_b, ventaja=_v(sede), d=d)
        pred_mayor = predecir(r_a + 100.0, r_b, ventaja=_v(sede), d=d)
        assert pred_mayor.p_w >= pred_base.p_w - 1e-9

    # ── Tests de clamp ─────────────────────────────────────────────

    def test_mismatch_extremo_aplica_clamp_sin_error(self) -> None:
        """2400 vs 800, neutral, d=0.5: clamp aplica, suma=1, sin raise."""
        pred = predecir(2400.0, 800.0, ventaja=_v("neutral"), d=0.5)
        assert pred.p_w >= 0.0
        assert pred.p_d >= 0.0
        assert pred.p_l >= 0.0
        assert abs(pred.p_w + pred.p_d + pred.p_l - 1.0) < 1e-6

    def test_d_cero_recupera_elo_puro(self) -> None:
        """d=0: P_D=0, P_A=E_A."""
        pred = predecir(1500.0, 1400.0, ventaja=_v("neutral"), d=0.001)
        E_A = 1.0 / (1.0 + 10.0 ** ((1400.0 - 1500.0) / 400.0))
        assert pred.p_d == pytest.approx(0.0, abs=0.001)
        assert pred.p_w == pytest.approx(E_A, abs=0.001)

    @given(r_a=_ratings, r_b=_ratings, d=_d_valido, sede=_sedes)
    @settings(max_examples=200)
    def test_invariante_suma_post_clamp(
        self, r_a: float, r_b: float, d: float, sede: TipoSede
    ) -> None:
        """Post-renormalizacion la suma esta a < 1e-6 de 1.0 (property-based)."""
        pred = predecir(r_a, r_b, ventaja=_v(sede), d=d)
        suma = pred.p_w + pred.p_d + pred.p_l
        assert abs(suma - 1.0) < 1e-6, f"Suma={suma}"

    # ── Tests de validacion de entrada ─────────────────────────────

    @pytest.mark.parametrize("d_invalido", [0.0, 1.0, -0.1, 1.5])
    def test_d_fuera_de_rango_lanza_value_error(self, d_invalido: float) -> None:
        """d <= 0 o d >= 1 → ValueError."""
        with pytest.raises(ValueError, match="d debe estar en"):
            predecir(1500.0, 1500.0, ventaja=_v("neutral"), d=d_invalido)

    @pytest.mark.parametrize("rating_a,rating_b", [(0.0, 1500.0), (1500.0, 0.0), (-100.0, 1500.0)])
    def test_ratings_no_positivos_lanzan_value_error(
        self, rating_a: float, rating_b: float
    ) -> None:
        """Ratings <= 0 → ValueError."""
        with pytest.raises(ValueError, match="debe ser finito y > 0"):
            predecir(rating_a, rating_b, ventaja=_v("neutral"), d=0.3)

    # ── Tests de predecir_con_diagnostico ──────────────────────────

    def test_diagnostico_detecta_clamp_en_mismatch(self) -> None:
        """predecir_con_diagnostico detecta clamp en mismatch extremo."""
        _, fue_clampeado = predecir_con_diagnostico(2400.0, 800.0, ventaja=_v("neutral"), d=0.5)
        assert fue_clampeado

    def test_diagnostico_no_detecta_clamp_en_equilibrio(self) -> None:
        """predecir_con_diagnostico no detecta clamp en partido equilibrado."""
        _, fue_clampeado = predecir_con_diagnostico(1500.0, 1500.0, ventaja=_v("neutral"), d=0.3)
        assert not fue_clampeado


class TestFormulaDavidson:
    """R1: la prediccion es exactamente la formula de Davidson sobre E_A."""

    @pytest.mark.parametrize(
        ("r_a", "r_b", "ventaja", "d"),
        [(1700.0, 1500.0, 0.0, 0.25), (1450.0, 1620.0, 100.0, 0.31), (1800.0, 1800.0, 0.0, 0.2)],
    )
    def test_r1_formula_exacta(self, r_a: float, r_b: float, ventaja: float, d: float) -> None:
        e_a = 1.0 / (1.0 + 10.0 ** ((r_b - (r_a + ventaja)) / 400.0))
        e_b = 1.0 - e_a
        p_e = 2.0 * d * (e_a * e_b) ** 0.5
        pred = predecir(r_a, r_b, ventaja=ventaja, d=d)
        assert pred.p_d == pytest.approx(p_e, rel=1e-9)
        assert pred.p_w == pytest.approx(e_a - p_e / 2.0, rel=1e-9)
        assert pred.p_l == pytest.approx(e_b - p_e / 2.0, rel=1e-9)


# ── Tests del adapter Capa0Predictor ────────────────────────────────


def _parametros(ratings: dict[str, float], d: float = 0.3) -> ParametrosCapa0:
    return ParametrosCapa0(
        ratings={Equipo(n): r for n, r in ratings.items()},
        d=d,
        ventaja_local=100.0,
        rating_inicial=1500.0,
    )


def _contexto(local: str, visitante: str, sede: TipoSedeEnum) -> ContextoPrediccion:
    return ContextoPrediccion(
        partido=Partido(
            equipo_local=Equipo(nombre=local),
            equipo_visitante=Equipo(nombre=visitante),
            fecha=date(2022, 6, 1),
            tipo_sede=sede,
        ),
    )


class TestCapa0PredictorAdapter:
    """Tests del adapter Capa0Predictor (CapaPredictiva) con parametros obligatorios."""

    def test_capa0_predictor_implementa_capa_predictiva(self) -> None:
        """Capa0Predictor cumple CapaPredictiva (mypy lo verifica en la asignacion)."""
        predictor: CapaPredictiva = Capa0Predictor(_parametros({"A": 1500.0}))
        assert callable(predictor.predecir)

    def test_constructor_exige_parametros(self) -> None:
        """Sin parametros no se puede construir: no hay ratings ni d por default (ADR-006)."""
        with pytest.raises(TypeError):
            Capa0Predictor()  # type: ignore[call-arg]

    def test_capa0_predictor_predice_correctamente_desde_contexto(self) -> None:
        """Capa0Predictor con contexto devuelve misma prediccion que predecir()."""
        predictor = Capa0Predictor(_parametros({"Argentina": 2000.0, "Brazil": 1800.0}))

        pred_adapter = predictor.predecir(_contexto("Argentina", "Brazil", TipoSedeEnum.LOCAL))
        pred_funcion = predecir(2000.0, 1800.0, ventaja=100.0, d=0.3)

        assert pred_adapter.p_w == pytest.approx(pred_funcion.p_w, rel=1e-6)
        assert pred_adapter.p_d == pytest.approx(pred_funcion.p_d, rel=1e-6)
        assert pred_adapter.p_l == pytest.approx(pred_funcion.p_l, rel=1e-6)

    def test_ventaja_local_sale_de_los_parametros(self) -> None:
        """La ventaja de local es configurable (RNF-005), no un 100 fijo."""
        params = ParametrosCapa0(
            ratings={Equipo("A"): 1500.0, Equipo("B"): 1500.0},
            d=0.3,
            ventaja_local=60.0,
            rating_inicial=1500.0,
        )
        pred = Capa0Predictor(params).predecir(_contexto("A", "B", TipoSedeEnum.LOCAL))
        esperado = predecir(1500.0, 1500.0, ventaja=60.0, d=0.3)
        assert pred.p_w == pytest.approx(esperado.p_w, rel=1e-9)

    def test_sede_visitante_invierte_la_ventaja(self) -> None:
        """VISITANTE: el equipo listado primero juega en casa del rival."""
        assert ventaja_por_sede(TipoSedeEnum.VISITANTE, 100.0) == -100.0
        assert ventaja_por_sede(TipoSedeEnum.NEUTRAL, 100.0) == 0.0
        assert ventaja_por_sede(TipoSedeEnum.LOCAL, 100.0) == 100.0

    def test_capa0_predictor_equipo_no_en_ratings_usa_rating_inicial(self) -> None:
        """Equipo sin rating → usa el rating inicial de los parametros (RF-001)."""
        predictor = Capa0Predictor(_parametros({"Argentina": 2000.0}))

        pred = predictor.predecir(_contexto("Argentina", "Desconocido", TipoSedeEnum.NEUTRAL))
        pred_esperado = predecir(2000.0, 1500.0, ventaja=0.0, d=0.3)

        assert pred.p_w == pytest.approx(pred_esperado.p_w, rel=1e-6)

    @pytest.mark.parametrize("d_invalido", [0.0, 1.0, -0.1])
    def test_parametros_rechazan_d_invalido(self, d_invalido: float) -> None:
        """d <= 0 o d >= 1 → ValueError al construir los parametros."""
        with pytest.raises(ValueError, match="d debe estar en"):
            _parametros({}, d=d_invalido)

    def test_parametros_rechazan_rating_no_finito(self) -> None:
        with pytest.raises(ValueError, match="rating invalido"):
            _parametros({"A": float("nan")})
