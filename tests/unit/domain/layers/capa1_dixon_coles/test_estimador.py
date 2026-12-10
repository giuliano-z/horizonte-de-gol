"""EstimadorDixonColes (RF-003): MLE ponderada, prior Elo y comportamiento no deseado."""

from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa1, Equipo
from horizonte_de_gol.domain.layers.capa1_dixon_coles import estimador as modulo_estimador
from horizonte_de_gol.domain.layers.capa1_dixon_coles._modelo import matriz_marcadores
from horizonte_de_gol.domain.layers.capa1_dixon_coles.estimador import EstimadorDixonColes

_REFERENCIA = date(2026, 6, 11)
_CONFIG = ConfiguracionCapa1()
_ALPHA = {"A": 0.6, "B": 0.3, "C": 0.1, "D": 0.0, "E": -0.2, "F": -0.35, "G": -0.45}
_BETA = {"A": 0.5, "B": 0.35, "C": 0.0, "D": 0.1, "E": -0.15, "F": -0.3, "G": -0.5}
_MU, _GAMMA, _RHO = 0.1, 0.25, -0.1


def _df(filas: list[tuple[date, str, str, int, int, str]]) -> pd.DataFrame:
    return pd.DataFrame(
        filas,
        columns=[
            "fecha",
            "equipo_local",
            "equipo_visitante",
            "goles_local",
            "goles_visitante",
            "tipo_sede",
        ],
    )


def _sinteticos(n: int, seed: int = 7, dias: int = 700) -> pd.DataFrame:
    """Partidos simulados con el MISMO proceso Dixon-Coles que se estima."""
    rng = np.random.default_rng(seed)
    equipos = list(_ALPHA)
    filas = []
    for k in range(n):
        local, visitante = (str(e) for e in rng.choice(equipos, size=2, replace=False))
        sede = ("neutral", "local", "local", "visitante")[k % 4]
        h_local = 1.0 if sede == "local" else 0.0
        h_visit = 1.0 if sede == "visitante" else 0.0
        lam = np.exp(_MU + _ALPHA[local] - _BETA[visitante] + _GAMMA * h_local)
        mu = np.exp(_MU + _ALPHA[visitante] - _BETA[local] + _GAMMA * h_visit)
        m = matriz_marcadores(float(lam), float(mu), _RHO).ravel()
        celda = int(rng.choice(m.size, p=m))
        gl, gv = divmod(celda, 9)
        fecha = _REFERENCIA - timedelta(days=1 + int(rng.integers(0, dias)))
        filas.append((fecha, local, visitante, gl, gv, sede))
    df = _df(filas).sort_values("fecha", kind="stable").reset_index(drop=True)
    return df


def _ratings(**extra: float) -> dict[Equipo, float]:
    base = {Equipo(e): 1500.0 + 400.0 * (_ALPHA[e] + _BETA[e]) / 2 for e in _ALPHA}
    base.update({Equipo(k): v for k, v in extra.items()})
    return base


def _estimador(ratings: dict[Equipo, float] | None = None, **cfg: float) -> EstimadorDixonColes:
    config = ConfiguracionCapa1(**cfg) if cfg else _CONFIG  # type: ignore[arg-type]
    return EstimadorDixonColes(config, ratings or _ratings(), 1500.0, _REFERENCIA)


@pytest.fixture(scope="module")
def ajuste() -> tuple[object, object]:
    return _estimador().estimar(_sinteticos(9000))


class TestRecuperacion:
    def test_recupera_parametros_globales(self, ajuste: tuple) -> None:  # type: ignore[type-arg]
        parametros, _ = ajuste
        assert parametros.gamma == pytest.approx(_GAMMA, abs=0.05)
        assert parametros.rho == pytest.approx(_RHO, abs=0.05)

    def test_recupera_ataque_y_defensa_salvo_la_media(self, ajuste: tuple) -> None:  # type: ignore[type-arg]
        """La escala es identificable a menos de una constante: se comparan centrados."""
        parametros, _ = ajuste
        nombres = list(_ALPHA)
        alpha = np.array([parametros.de(Equipo(e)).alpha for e in nombres])
        beta = np.array([parametros.de(Equipo(e)).beta for e in nombres])
        alpha_real = np.array([_ALPHA[e] for e in nombres])
        beta_real = np.array([_BETA[e] for e in nombres])
        np.testing.assert_allclose(alpha - alpha.mean(), alpha_real - alpha_real.mean(), atol=0.08)
        np.testing.assert_allclose(beta - beta.mean(), beta_real - beta_real.mean(), atol=0.08)

    def test_prior_centra_ataque_y_defensa_en_cero(self, ajuste: tuple) -> None:  # type: ignore[type-arg]
        parametros, _ = ajuste
        estimados = [p for p in parametros.equipos.values() if not p.baja_confianza]
        assert np.mean([p.alpha for p in estimados]) == pytest.approx(0.0, abs=1e-6)
        assert np.mean([p.beta for p in estimados]) == pytest.approx(0.0, abs=1e-6)

    def test_diagnostico(self, ajuste: tuple) -> None:  # type: ignore[type-arg]
        _, diagnostico = ajuste
        assert diagnostico.n_partidos == 9000
        assert diagnostico.n_equipos_estimados == 7
        assert diagnostico.log_verosimilitud < 0
        assert diagnostico.iteraciones > 0
        assert diagnostico.como_dict()["fecha_referencia"] == "2026-06-11"


class TestFechaYPeso:
    def test_partidos_posteriores_a_la_referencia_no_cambian_nada(self) -> None:
        """Sin fuga de datos: agregar partidos futuros no altera el ajuste."""
        df = _sinteticos(1500)
        futuro = _df(
            [(_REFERENCIA + timedelta(days=i), "A", "G", 0, 7, "local") for i in range(50)]
        )
        futuro_nuevo = _df([(_REFERENCIA + timedelta(days=3), "Recien", "A", 1, 0, "neutral")])
        base = _estimador().estimar(df)
        con_futuro = _estimador().estimar(pd.concat([df, futuro, futuro_nuevo], ignore_index=True))
        assert base == con_futuro
        assert not con_futuro[0].conoce(Equipo("Recien"))

    def test_partidos_bajo_el_peso_minimo_quedan_fuera(self) -> None:
        df = _sinteticos(1500)
        viejos = _df([(date(1990, 1, 1), "A", "G", 0, 9, "local")] * 20)
        base, d1 = _estimador().estimar(df)
        con_viejos, d2 = _estimador().estimar(pd.concat([viejos, df], ignore_index=True))
        assert d1.n_partidos == d2.n_partidos
        assert base.de(Equipo("A")) == con_viejos.de(Equipo("A"))

    def test_partidos_recientes_pesan_mas(self) -> None:
        """Un equipo que goleaba hace 2 anios y ahora pierde: el ajuste sigue lo reciente."""
        df = _sinteticos(3000)
        hace_dos = _REFERENCIA - timedelta(days=730)
        viejo = [(hace_dos + timedelta(days=i), "H", "D", 4, 0, "neutral") for i in range(15)]
        nuevo = [
            (_REFERENCIA - timedelta(days=30 - i), "H", "D", 0, 4, "neutral") for i in range(15)
        ]
        todo = pd.concat([_df(viejo), df, _df(nuevo)], ignore_index=True)
        todo = todo.sort_values("fecha", kind="stable").reset_index(drop=True)
        parametros, _ = _estimador(_ratings(H=1500.0)).estimar(todo)
        assert parametros.de(Equipo("H")).alpha < parametros.de(Equipo("D")).alpha


class TestPriorElo:
    def test_equipo_con_pocos_partidos_usa_elo_y_queda_marcado(self) -> None:
        df = _sinteticos(1500)
        extra = _df(
            [
                (_REFERENCIA - timedelta(days=10), "Fuerte", "G", 3, 0, "neutral"),
                (_REFERENCIA - timedelta(days=9), "Debil", "A", 0, 3, "neutral"),
            ]
        )
        todo = pd.concat([df, extra], ignore_index=True)
        ratings = _ratings(Fuerte=1900.0, Debil=1200.0)
        parametros, diagnostico = _estimador(ratings).estimar(todo)

        fuerte, debil = parametros.de(Equipo("Fuerte")), parametros.de(Equipo("Debil"))
        assert fuerte.baja_confianza and debil.baja_confianza
        assert fuerte.n_partidos == 1
        assert fuerte.alpha > debil.alpha
        assert fuerte.beta > debil.beta
        assert diagnostico.n_equipos_baja_confianza == 2
        assert not parametros.de(Equipo("A")).baja_confianza

    def test_equipo_desconocido_usa_por_defecto(self) -> None:
        parametros, _ = _estimador().estimar(_sinteticos(1500))
        assert not parametros.conoce(Equipo("Atlantis"))
        assert parametros.de(Equipo("Atlantis")) == parametros.por_defecto
        assert parametros.por_defecto.baja_confianza

    def test_equipo_que_nunca_recibe_goles_no_diverge(self) -> None:
        """5 vallas invictas: sin el prior, beta se iria a infinito."""
        df = _sinteticos(1500)
        muro = _df(
            [(_REFERENCIA - timedelta(days=20 + i), "Muro", "E", 0, 0, "neutral") for i in range(6)]
        )
        parametros, _ = _estimador(_ratings(Muro=1500.0)).estimar(
            pd.concat([df, muro], ignore_index=True)
        )
        muro_p = parametros.de(Equipo("Muro"))
        assert not muro_p.baja_confianza
        assert np.isfinite(muro_p.beta) and muro_p.beta < 3.0


class TestComportamientoNoDeseado:
    def test_training_vacio_lanza_value_error(self) -> None:
        df = _df([(date(2030, 1, 1), "A", "B", 1, 0, "local")])
        with pytest.raises(ValueError, match="Training set vacio"):
            _estimador().estimar(df)

    def test_sin_equipos_suficientes_lanza_value_error(self) -> None:
        df = _df([(_REFERENCIA - timedelta(days=5), "A", "B", 1, 0, "local")])
        with pytest.raises(ValueError, match="Menos de 2 equipos"):
            _estimador().estimar(df)

    def test_tipo_sede_invalido_lanza_value_error(self) -> None:
        df = _sinteticos(200)
        df.loc[3, "tipo_sede"] = "marte"
        with pytest.raises(ValueError, match="tipo_sede invalido"):
            _estimador().estimar(df)

    def test_no_convergencia_lanza_runtime_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def _falla(*_a: object, **_k: object) -> SimpleNamespace:
            return SimpleNamespace(success=False, message="ABNORMAL", x=None, fun=0.0, nit=1)

        monkeypatch.setattr(modulo_estimador, "minimize", _falla)
        with pytest.raises(RuntimeError, match="no convergio"):
            _estimador().estimar(_sinteticos(300))

    def test_rho_en_la_cota_lanza_runtime_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        def _en_cota(fun, x0, **_k: object) -> SimpleNamespace:  # type: ignore[no-untyped-def]
            x = np.array(x0, dtype=float)
            x[-1] = -0.5
            return SimpleNamespace(success=True, message="", x=x, fun=fun(x)[0], nit=3)

        monkeypatch.setattr(modulo_estimador, "minimize", _en_cota)
        with pytest.raises(RuntimeError, match="cota"):
            _estimador().estimar(_sinteticos(300))

    def test_determinismo(self) -> None:
        df = _sinteticos(800)
        assert _estimador().estimar(df) == _estimador().estimar(df)
