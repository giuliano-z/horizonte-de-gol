"""Tests unitarios del EstimadorElo (RF-001)."""

from datetime import date
from pathlib import Path

import pandas as pd

from horizonte_de_gol.domain.entities import ConfiguracionCapa0, Equipo
from horizonte_de_gol.domain.layers.capa0_elo.estimador import EstimadorElo
from horizonte_de_gol.infrastructure.persistence.ratings_store import (
    cargar_ratings,
    rating_de,
)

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


def _estimador(tmp_path: Path, **kwargs: float) -> EstimadorElo:
    """Crea un EstimadorElo con config por defecto + salida en tmp_path."""
    config = ConfiguracionCapa0(**kwargs)
    return EstimadorElo(config=config, salida=tmp_path / "ratings.json")


# ── tests ────────────────────────────────────────────────────────────


class TestEstimadorElo:
    """Suite de 8 tests para EstimadorElo (RF-001)."""

    def test_equipo_nuevo_tiene_rating_1500(self, tmp_path: Path) -> None:
        """Procesar DataFrame vacío: ningún equipo aparece en ratings,
        y rating_de devuelve 1500 para cualquier equipo."""
        est = _estimador(tmp_path)
        est.estimar(_df([]))

        ratings, _ = cargar_ratings(tmp_path / "ratings.json")
        assert len(ratings) == 0
        assert rating_de(ratings, Equipo("Brasil")) == 1500.0

    def test_un_partido_local_actualiza_ambos_ratings(self, tmp_path: Path) -> None:
        """Un partido local A 2-1 B: A sube, B baja respecto a 1500."""
        est = _estimador(tmp_path)
        est.estimar(_df([_fila("A", "B", 2, 1)]))

        ratings, _ = cargar_ratings(tmp_path / "ratings.json")
        assert ratings[Equipo("A")] > 1500.0
        assert ratings[Equipo("B")] < 1500.0

    def test_partido_neutral_no_aplica_ventaja_local(self, tmp_path: Path) -> None:
        """Mismo resultado (A 2-1 B) en sede neutral vs local produce
        ratings distintos (el ajuste de local afecta el cálculo de E)."""
        est_local = _estimador(tmp_path)
        est_local.estimar(_df([_fila("A", "B", 2, 1, neutral=False)]))

        est_neutral = _estimador(tmp_path)
        est_neutral.estimar(_df([_fila("A", "B", 2, 1, neutral=True)]))

        _ratings_local, _ = cargar_ratings(tmp_path / "ratings.json")
        # El segundo estimador usó el mismo archivo, pero tmp_path es
        # por función, así que usamos subdirectorios
        est_local2 = _estimador(tmp_path / "local")
        est_local2.estimar(_df([_fila("A", "B", 2, 1, neutral=False)]))
        est_neutral2 = _estimador(tmp_path / "neutral")
        est_neutral2.estimar(_df([_fila("A", "B", 2, 1, neutral=True)]))

        r_local, _ = cargar_ratings(tmp_path / "local" / "ratings.json")
        r_neutral, _ = cargar_ratings(tmp_path / "neutral" / "ratings.json")

        # En sede local, A tiene ventaja de +100, por lo que su E_A es
        # mayor → gana menos puntos que en sede neutral.
        # Por lo tanto, en neutral A debería tener rating más alto
        # (porque ganó sin la ventaja de local).
        assert r_neutral[Equipo("A")] > r_local[Equipo("A")], (
            f"Esperaba rating mayor en neutral, "
            f"local={r_local[Equipo('A')]:.4f}, neutral={r_neutral[Equipo('A')]:.4f}"
        )

    def test_suma_de_cambios_es_cero(self, tmp_path: Path) -> None:
        """Invariante Elo: la suma de los cambios de rating es 0
        (lo que un equipo gana, el otro lo pierde)."""
        est = _estimador(tmp_path)
        est.estimar(_df([_fila("A", "B", 2, 1)]))

        ratings, _ = cargar_ratings(tmp_path / "ratings.json")
        delta_a = ratings[Equipo("A")] - 1500.0
        delta_b = ratings[Equipo("B")] - 1500.0
        assert abs(delta_a + delta_b) < 1e-9, (
            f"Suma de cambios no es cero: {delta_a} + {delta_b} = {delta_a + delta_b}"
        )

    def test_empate_acerca_ratings_si_eran_distintos(self, tmp_path: Path) -> None:
        """Si A tiene rating más alto que B, un empate los acerca."""
        # Primero: procesar partidos para que A tenga rating > B
        est = _estimador(tmp_path)
        est.estimar(
            _df(
                [
                    _fila("A", "B", 3, 0),  # A gana, se distancia
                ]
            )
        )
        ratings_antes, _ = cargar_ratings(tmp_path / "ratings.json")
        r_a_antes = ratings_antes[Equipo("A")]
        r_b_antes = ratings_antes[Equipo("B")]
        assert r_a_antes > r_b_antes

        # Segundo: empate entre A y B
        est2 = _estimador(tmp_path / "empate")
        # Inicializamos ratings internos para simular estado previo
        est2._ratings = {Equipo("A"): r_a_antes, Equipo("B"): r_b_antes}
        est2.estimar(_df([_fila("A", "B", 1, 1)]))

        ratings_despues, _ = cargar_ratings(tmp_path / "empate" / "ratings.json")
        r_a_despues = ratings_despues[Equipo("A")]
        r_b_despues = ratings_despues[Equipo("B")]

        # A baja, B sube (se acercan)
        assert r_a_despues < r_a_antes, f"A debería bajar: {r_a_despues} < {r_a_antes}"
        assert r_b_despues > r_b_antes, f"B debería subir: {r_b_despues} > {r_b_antes}"
        # La diferencia se reduce
        diff_antes = r_a_antes - r_b_antes
        diff_despues = r_a_despues - r_b_despues
        assert diff_despues < diff_antes, (
            f"La diferencia debería reducirse: antes={diff_antes:.4f}, después={diff_despues:.4f}"
        )

    def test_empate_entre_iguales_no_cambia_ratings(self, tmp_path: Path) -> None:
        """Empate 1-1 entre A y B con mismo rating inicial (1500) y sede
        neutral: ambos ratings no cambian (tolerancia 1e-9)."""
        est = _estimador(tmp_path)
        est.estimar(_df([_fila("A", "B", 1, 1, neutral=True)]))

        ratings, _ = cargar_ratings(tmp_path / "ratings.json")
        assert abs(ratings[Equipo("A")] - 1500.0) < 1e-9
        assert abs(ratings[Equipo("B")] - 1500.0) < 1e-9

    def test_orden_cronologico_importa(self, tmp_path: Path) -> None:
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

        est1 = _estimador(tmp_path / "orden1")
        est1.estimar(_df(partidos))

        est2 = _estimador(tmp_path / "orden2")
        est2.estimar(_df(orden_inverso))

        r1, _ = cargar_ratings(tmp_path / "orden1" / "ratings.json")
        r2, _ = cargar_ratings(tmp_path / "orden2" / "ratings.json")

        # Al menos un equipo debe tener rating distinto
        distintos = sum(
            1
            for eq in [Equipo("A"), Equipo("B"), Equipo("C")]
            if abs(r1.get(eq, 1500) - r2.get(eq, 1500)) > 1e-9
        )
        assert distintos >= 1, "Todos los ratings son iguales sin importar el orden"

    def test_k_y_ventaja_son_configurables(self, tmp_path: Path) -> None:
        """Dos estimadores con distinto K producen ratings distintos
        para el mismo partido."""
        partido = _df([_fila("A", "B", 2, 1)])

        est_k32 = _estimador(tmp_path / "k32", k=32.0)
        est_k32.estimar(partido)

        est_k20 = _estimador(tmp_path / "k20", k=20.0)
        est_k20.estimar(partido)

        r_k32, _ = cargar_ratings(tmp_path / "k32" / "ratings.json")
        r_k20, _ = cargar_ratings(tmp_path / "k20" / "ratings.json")

        # Con K=32, el cambio es mayor que con K=20
        delta_k32 = abs(r_k32[Equipo("A")] - 1500.0)
        delta_k20 = abs(r_k20[Equipo("A")] - 1500.0)
        assert delta_k32 > delta_k20, (
            f"Con K=32 el cambio ({delta_k32:.4f}) debería ser mayor que con K=20 ({delta_k20:.4f})"
        )
