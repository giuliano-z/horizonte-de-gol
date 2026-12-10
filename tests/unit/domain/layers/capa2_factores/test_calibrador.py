"""Calibracion de coeficientes de Capa 2 (ADR-008)."""

from datetime import date
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import minimize

from horizonte_de_gol.domain.entities import ConfiguracionCapa2, ConfiguracionPipeline
from horizonte_de_gol.domain.layers.capa2_factores import calibrador
from horizonte_de_gol.domain.layers.capa2_factores.calibrador import (
    calibrar_coeficientes,
    log_loss_y_gradiente,
)


def _datos(n: int, c_real: np.ndarray, seed: int = 1) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    logits = rng.normal([0.3, -0.2], 0.6, size=(n, 2))
    valores = rng.uniform(-1, 1, size=(n, len(c_real)))
    z = np.column_stack(
        [logits[:, 0] + valores @ c_real, np.zeros(n), logits[:, 1] - valores @ c_real]
    )
    p = np.exp(z) / np.exp(z).sum(axis=1, keepdims=True)
    y = np.array([rng.choice(3, p=fila) for fila in p], dtype=np.int64)
    return logits, valores, y


def test_gradiente_coincide_con_diferencias_finitas() -> None:
    logits, valores, y = _datos(300, np.array([0.4, -0.2]))
    c = np.array([0.1, 0.3])
    _, grad = log_loss_y_gradiente(c, logits, valores, y)
    h = 1e-6
    for i in range(2):
        e = np.zeros(2)
        e[i] = h
        num = (
            log_loss_y_gradiente(c + e, logits, valores, y)[0]
            - log_loss_y_gradiente(c - e, logits, valores, y)[0]
        ) / (2 * h)
        assert grad[i] == pytest.approx(num, abs=1e-7)


def test_recupera_coeficientes_sinteticos() -> None:
    c_real = np.array([0.5, -0.3, 0.0])
    logits, valores, y = _datos(20000, c_real)
    resultado = minimize(
        log_loss_y_gradiente, np.zeros(3), args=(logits, valores, y), jac=True, method="L-BFGS-B"
    )
    np.testing.assert_allclose(resultado.x, c_real, atol=0.06)


def test_coeficientes_en_cero_son_la_base() -> None:
    logits, valores, y = _datos(100, np.array([0.5]))
    con_cero = log_loss_y_gradiente(np.zeros(1), logits, valores, y)[0]
    z = np.column_stack([logits[:, 0], np.zeros(100), logits[:, 1]])
    log_p = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
    assert con_cero == pytest.approx(-log_p[np.arange(100), y].mean())


_VACIO = pd.DataFrame(
    columns=[
        "fecha",
        "equipo_local",
        "equipo_visitante",
        "goles_local",
        "goles_visitante",
        "tipo_sede",
    ]
)


def _config(*activos: str) -> ConfiguracionPipeline:
    return ConfiguracionPipeline(capa2=ConfiguracionCapa2(factores_activos=frozenset(activos)))


def test_sin_factores_activos_falla() -> None:
    with pytest.raises(ValueError, match="No hay factores"):
        calibrar_coeficientes(_VACIO, _config(), date(2026, 6, 11))


def test_factor_desconocido_falla() -> None:
    with pytest.raises(ValueError, match="no registrados"):
        calibrar_coeficientes(_VACIO, _config("clima"), date(2026, 6, 11))


def test_ventana_vacia_falla() -> None:
    with pytest.raises(ValueError, match="No hay partidos"):
        calibrar_coeficientes(_VACIO, _config("forma"), date(2026, 6, 11))


def test_no_convergencia_y_cota(monkeypatch: pytest.MonkeyPatch) -> None:
    """N: el optimizador que falla o un coeficiente pegado a la cota dan RuntimeError."""
    df = pd.DataFrame(
        [(date(2026, 1, d), "A", "B", 1, 0, "neutral") for d in range(1, 20)],
        columns=_VACIO.columns,
    )
    monkeypatch.setattr(calibrador, "_base_al", lambda *_a: _BaseFija())

    monkeypatch.setattr(
        calibrador, "minimize", lambda *_a, **_k: SimpleNamespace(success=False, message="x")
    )
    with pytest.raises(RuntimeError, match="no convergio"):
        calibrar_coeficientes(df, _config("forma"), date(2026, 6, 11))

    monkeypatch.setattr(
        calibrador,
        "minimize",
        lambda *_a, **_k: SimpleNamespace(success=True, x=np.array([3.0]), fun=0.5),
    )
    with pytest.raises(RuntimeError, match="cota"):
        calibrar_coeficientes(df, _config("forma"), date(2026, 6, 11))


class _BaseFija:
    def predecir(self, _contexto: object) -> SimpleNamespace:
        return SimpleNamespace(p_w=0.4, p_d=0.3, p_l=0.3)


def test_base_de_cada_bloque_no_ve_partidos_desde_el_bloque(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sin fuga: la base de un bloque se estima solo con partidos anteriores a su inicio."""
    vistos: list[tuple[date, date]] = []

    def _espia(previos: pd.DataFrame, _config: object, desde: date) -> _BaseFija:
        anteriores = previos[previos["fecha"] < desde]
        ultimo = max(anteriores["fecha"]) if not anteriores.empty else date.min
        vistos.append((desde, ultimo))
        return _BaseFija()

    df = pd.DataFrame(
        [(date(2025, m, 1), "A", "B", m % 3, 1, "neutral") for m in range(1, 13)],
        columns=_VACIO.columns,
    )
    monkeypatch.setattr(calibrador, "_base_al", _espia)
    monkeypatch.setattr(
        calibrador,
        "minimize",
        lambda *_a, **_k: SimpleNamespace(success=True, x=np.array([0.1]), fun=1.0),
    )
    calibrar_coeficientes(df, _config("forma"), date(2026, 1, 1))
    assert vistos
    assert all(ultimo < desde for desde, ultimo in vistos)
