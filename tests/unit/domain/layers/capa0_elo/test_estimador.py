"""Tests unitarios del EstimadorElo (RF-001).

ADR-006: el estimador devuelve los ratings en vez de persistirlos. El arnes
cambio (se lee lo que devuelve `estimar`), las aserciones son las mismas.
"""

from datetime import date

import pandas as pd
import pytest

from horizonte_de_gol.domain.entities import ConfiguracionCapa0, Equipo, ParametrosCapa0
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo

# ── helpers ──────────────────────────────────────────────────────────


def _fila(
    local: str,
    visitante: str,
    gl: int,
    gv: int,
    neutral: bool = False,
    fecha: str = "2024-01-01",
) -> dict[str, object]:
    """Crea una fila de DataFrame en el formato de COLUMNAS_REQUERIDAS."""
    return {
        "fecha": date.fromisoformat(fecha),
        "equipo_local": local,
        "equipo_visitante": visitante,
        "goles_local": gl,
        "goles_visitante": gv,
        "tipo_sede": "neutral" if neutral else "local",
    }


def _df(filas: list[dict[str, object]]) -> pd.DataFrame:
    """Construye un DataFrame con el formato que produce cargar_historico()."""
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


def _estimador(**kwargs: float) -> EstimadorElo:
    """Crea un EstimadorElo con config por defecto (o la que se pase)."""
    return EstimadorElo(config=ConfiguracionCapa0(**kwargs))


# ── tests ────────────────────────────────────────────────────────────


class TestEstimadorElo:
    """Suite de 8 tests para EstimadorElo (RF-001)."""

    def test_equipo_nuevo_tiene_rating_1500(self) -> None:
        """Procesar DataFrame vacío: ningún equipo aparece en ratings,
        y rating_de devuelve 1500 para cualquier equipo."""
        ratings = _estimador().estimar(_df([]))

        assert len(ratings) == 0
        parametros = ParametrosCapa0(
            ratings=ratings, d=0.3, ventaja_local=100.0, rating_inicial=1500.0
        )
        assert parametros.rating_de(Equipo("Brasil")) == 1500.0

    def test_un_partido_local_actualiza_ambos_ratings(self) -> None:
        """Un partido local A 2-1 B: A sube, B baja respecto a 1500."""
        ratings = _estimador().estimar(_df([_fila("A", "B", 2, 1)]))

        assert ratings[Equipo("A")] > 1500.0
        assert ratings[Equipo("B")] < 1500.0

    def test_partido_neutral_no_aplica_ventaja_local(self) -> None:
        """Mismo resultado (A 2-1 B) en sede neutral vs local produce
        ratings distintos (el ajuste de local afecta el cálculo de E)."""
        r_local = _estimador().estimar(_df([_fila("A", "B", 2, 1, neutral=False)]))
        r_neutral = _estimador().estimar(_df([_fila("A", "B", 2, 1, neutral=True)]))

        # En sede local, A tiene ventaja de +100, por lo que su E_A es
        # mayor → gana menos puntos que en sede neutral.
        assert r_neutral[Equipo("A")] > r_local[Equipo("A")], (
            f"Esperaba rating mayor en neutral, "
            f"local={r_local[Equipo('A')]:.4f}, neutral={r_neutral[Equipo('A')]:.4f}"
        )

    def test_suma_de_cambios_es_cero(self) -> None:
        """Invariante Elo: la suma de los cambios de rating es 0
        (lo que un equipo gana, el otro lo pierde)."""
        ratings = _estimador().estimar(_df([_fila("A", "B", 2, 1)]))

        delta_a = ratings[Equipo("A")] - 1500.0
        delta_b = ratings[Equipo("B")] - 1500.0
        assert abs(delta_a + delta_b) < 1e-9, (
            f"Suma de cambios no es cero: {delta_a} + {delta_b} = {delta_a + delta_b}"
        )

    def test_empate_acerca_ratings_si_eran_distintos(self) -> None:
        """Si A tiene rating más alto que B, un empate los acerca."""
        ratings_antes = _estimador().estimar(_df([_fila("A", "B", 3, 0)]))
        r_a_antes = ratings_antes[Equipo("A")]
        r_b_antes = ratings_antes[Equipo("B")]
        assert r_a_antes > r_b_antes

        # Empate entre A y B, partiendo del estado previo
        ratings_despues = _estimador().estimar(
            _df([_fila("A", "B", 1, 1)]), ratings_iniciales=ratings_antes
        )
        r_a_despues = ratings_despues[Equipo("A")]
        r_b_despues = ratings_despues[Equipo("B")]

        # A baja, B sube (se acercan)
        assert r_a_despues < r_a_antes, f"A debería bajar: {r_a_despues} < {r_a_antes}"
        assert r_b_despues > r_b_antes, f"B debería subir: {r_b_despues} > {r_b_antes}"
        diff_antes = r_a_antes - r_b_antes
        diff_despues = r_a_despues - r_b_despues
        assert diff_despues < diff_antes, (
            f"La diferencia debería reducirse: antes={diff_antes:.4f}, después={diff_despues:.4f}"
        )

    def test_empate_entre_iguales_no_cambia_ratings(self) -> None:
        """Empate 1-1 entre A y B con mismo rating inicial (1500) y sede
        neutral: ambos ratings no cambian (tolerancia 1e-9)."""
        ratings = _estimador().estimar(_df([_fila("A", "B", 1, 1, neutral=True)]))

        assert abs(ratings[Equipo("A")] - 1500.0) < 1e-9
        assert abs(ratings[Equipo("B")] - 1500.0) < 1e-9

    def test_orden_cronologico_importa(self) -> None:
        """Mismos 3 partidos en orden distinto producen ratings finales
        distintos (el algoritmo Elo es sensible al orden)."""
        partidos = [
            _fila("A", "B", 2, 0, fecha="2024-01-01"),
            _fila("B", "C", 1, 0, fecha="2024-01-02"),
            _fila("C", "A", 3, 1, fecha="2024-01-03"),
        ]
        orden_inverso = [
            _fila("C", "A", 3, 1, fecha="2024-01-01"),
            _fila("B", "C", 1, 0, fecha="2024-01-02"),
            _fila("A", "B", 2, 0, fecha="2024-01-03"),
        ]

        r1 = _estimador().estimar(_df(partidos))
        r2 = _estimador().estimar(_df(orden_inverso))

        distintos = sum(
            1
            for eq in [Equipo("A"), Equipo("B"), Equipo("C")]
            if abs(r1.get(eq, 1500) - r2.get(eq, 1500)) > 1e-9
        )
        assert distintos >= 1, "Todos los ratings son iguales sin importar el orden"

    def test_k_y_ventaja_son_configurables(self) -> None:
        """Dos estimadores con distinto K producen ratings distintos
        para el mismo partido."""
        partido = _df([_fila("A", "B", 2, 1)])

        r_k32 = _estimador(k=32.0).estimar(partido)
        r_k20 = _estimador(k=20.0).estimar(partido)

        delta_k32 = abs(r_k32[Equipo("A")] - 1500.0)
        delta_k20 = abs(r_k20[Equipo("A")] - 1500.0)
        assert delta_k32 > delta_k20, (
            f"Con K=32 el cambio ({delta_k32:.4f}) debería ser mayor que con K=20 ({delta_k20:.4f})"
        )

    def test_estimar_no_modifica_ratings_iniciales(self) -> None:
        """El estado previo que se pasa no se muta (el estimador trabaja sobre una copia)."""
        previos = {Equipo("A"): 1600.0, Equipo("B"): 1400.0}
        _estimador().estimar(_df([_fila("A", "B", 0, 1)]), ratings_iniciales=previos)
        assert previos == {Equipo("A"): 1600.0, Equipo("B"): 1400.0}


class TestEstimadorEntradaInvalida:
    """El estimador rechaza entradas que romperian Elo en silencio."""

    def test_historico_desordenado_lanza_value_error(self) -> None:
        df = _df([_fila("A", "B", 1, 0, fecha="2024-02-01"), _fila("B", "C", 1, 0)])
        with pytest.raises(ValueError, match="orden cronologico"):
            _estimador().estimar(df)

    def test_tipo_sede_invalido_lanza_value_error(self) -> None:
        df = _df([_fila("A", "B", 1, 0)])
        df["tipo_sede"] = "marte"
        with pytest.raises(ValueError, match="tipo_sede invalido"):
            _estimador().estimar(df)
