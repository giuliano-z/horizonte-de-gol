"""RF-010/011/012 sobre el Mundial 2026 real (ADR-009).

1. El YAML del torneo coincide con el dataset (ADR-005): grupos, partidos y llave.
2. Toda combinacion de 8 terceros tiene lugar en la llave.
3. RNF: 100.000 simulaciones de 48 equipos en mucho menos de 5 minutos.
"""

import math
import time
from datetime import date
from itertools import combinations
from pathlib import Path

import pandas as pd
import pytest

from horizonte_de_gol.domain.backtesting.torneo import recorrido_real
from horizonte_de_gol.domain.entities import (
    ContextoPrediccion,
    Equipo,
    ParametrosCapa1,
    ParametrosEquipoDC,
    Partido,
    PrediccionWDL,
    TipoSede,
)
from horizonte_de_gol.domain.layers.capa3_montecarlo.bracket import CupoTercero, asignar_terceros
from horizonte_de_gol.domain.layers.capa3_montecarlo.simulador import SimuladorTorneo
from horizonte_de_gol.infrastructure.data_loaders.fixture import cargar_torneo
from horizonte_de_gol.infrastructure.data_loaders.historico import (
    cargar_definiciones_por_penales,
    cargar_partidos_jugados,
)

_TORNEO = cargar_torneo(Path("data/torneos/mundial_2026.yaml"))
_FIN_GRUPOS = date(2026, 6, 27)


@pytest.fixture(scope="module")
def mundial() -> pd.DataFrame:
    df = pd.read_csv("data/raw/international_results.csv")
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df[(df["tournament"] == "FIFA World Cup") & (df["date"] >= _TORNEO.fecha_inicio)]


def test_partidos_de_grupo_coinciden_con_el_dataset(mundial: pd.DataFrame) -> None:
    reales = mundial[mundial["date"] <= _FIN_GRUPOS]
    esperados = {
        (r.date, r.home_team, r.away_team, "neutral" if r.neutral else "local")
        for r in reales.itertuples()
    }
    yaml = {
        (p.fecha, p.equipo_local.nombre, p.equipo_visitante.nombre, p.tipo_sede.value)
        for p in _TORNEO.partidos_grupo
    }
    assert len(reales) == 72
    assert yaml == esperados


Fila = tuple[int, int, int, str]  # puntos, diferencia de gol, goles a favor, equipo


def _clave(fila: Fila) -> tuple[int, int, int]:
    return (-fila[0], -fila[1], -fila[2])


def _tablas_reales(mundial: pd.DataFrame) -> dict[str, list[Fila]]:
    reales = mundial[mundial["date"] <= _FIN_GRUPOS]
    stats = {e.nombre: [0, 0, 0] for e in _TORNEO.equipos}
    columnas = ["home_team", "away_team", "home_score", "away_score"]
    for local, visitante, gl, gv in reales[columnas].itertuples(index=False, name=None):
        for equipo, gf, gc in ((str(local), int(gl), int(gv)), (str(visitante), int(gv), int(gl))):
            stats[equipo][0] += 3 if gf > gc else 1 if gf == gc else 0
            stats[equipo][1] += gf - gc
            stats[equipo][2] += gf
    return {
        letra: sorted(
            (
                (stats[e.nombre][0], stats[e.nombre][1], stats[e.nombre][2], e.nombre)
                for e in equipos
            ),
            key=_clave,
        )
        for letra, equipos in _TORNEO.grupos.items()
    }


def test_dieciseisavos_reales_encajan_en_la_llave(mundial: pd.DataFrame) -> None:
    """Cada cruce 73-88, resuelto con las tablas reales, se jugo en el dataset."""
    tablas = _tablas_reales(mundial)
    terceros = sorted((t[2] for t in tablas.values()), key=_clave)
    tercero_de = {letra: tabla[2][3] for letra, tabla in tablas.items()}
    mejores_nombres = {t[3] for t in terceros[:8]}
    mejores = {letra for letra in tablas if tercero_de[letra] in mejores_nombres}
    cruces_reales = {
        frozenset((r.home_team, r.away_team))
        for r in mundial[mundial["date"] > _FIN_GRUPOS].itertuples()
    }

    def resolver(origen: str) -> set[str]:
        if origen[0] in "12":
            return {tablas[origen[1]][int(origen[0]) - 1][3]}
        return {tercero_de[g] for g in origen[1:] if g in mejores}

    for cruce in _TORNEO.llave:
        if cruce.ronda != "dieciseisavos":
            continue
        a, b = resolver(cruce.origen_a), resolver(cruce.origen_b)
        assert any(frozenset((x, y)) in cruces_reales for x in a for y in b), cruce


def test_toda_combinacion_de_terceros_tiene_lugar() -> None:
    cupos = [
        CupoTercero(c.id, lado, frozenset(o[1:]))
        for c in _TORNEO.llave
        for lado, o in (("a", c.origen_a), ("b", c.origen_b))
        if o.startswith("3")
    ]
    combinaciones = list(combinations(sorted(_TORNEO.grupos), 8))
    assert len(combinaciones) == 495
    for combinacion in combinaciones:
        asignacion = asignar_terceros(cupos, frozenset(combinacion))
        assert sorted(asignacion.values()) == list(combinacion)
        for cupo in cupos:
            assert asignacion[cupo.clave] in cupo.grupos_permitidos


class _PredictorRating:
    """Predictor de juguete con un rating por equipo (indice alfabetico)."""

    def __init__(self) -> None:
        self._rating = {e: i / 47 for i, e in enumerate(_TORNEO.equipos)}

    def predecir(self, contexto: ContextoPrediccion) -> PrediccionWDL:
        p = contexto.partido
        sesgo = 0.3 * math.tanh(self._rating[p.equipo_local] - self._rating[p.equipo_visitante])
        return PrediccionWDL(p_w=0.37 + sesgo, p_d=0.26, p_l=0.37 - sesgo)


def _dc() -> ParametrosCapa1:
    return ParametrosCapa1(
        equipos={},
        intercepto=0.2,
        gamma=0.25,
        rho=-0.05,
        por_defecto=ParametrosEquipoDC(alpha=0.0, beta=0.0, baja_confianza=True, n_partidos=0),
        fecha_referencia=_TORNEO.fecha_inicio,
    )


def _contexto(partido: Partido) -> ContextoPrediccion:
    return ContextoPrediccion(partido=partido)


def test_100k_simulaciones_del_mundial_en_tiempo() -> None:
    """RNF: 100k simulaciones en menos de 5 minutos sin GPU.

    El test exige 60 s a proposito, mas estricto que el SRS: una regresion de performance
    se ve mucho antes de romper el requisito (hoy tarda ~1,5 s).
    """
    inicio = time.perf_counter()
    simulador = SimuladorTorneo(_TORNEO, _PredictorRating(), _dc(), _contexto)
    resultado = simulador.simular(100_000, 42)
    segundos = time.perf_counter() - inicio
    assert segundos < 60
    filas = resultado.equipos
    assert len(filas) == 48
    assert sum(f.p_campeon for f in filas) == pytest.approx(1.0)
    assert sum(f.p_clasifica for f in filas) == pytest.approx(32.0)
    assert sum(f.p_mejor_tercero for f in filas) == pytest.approx(8.0)
    assert sum(f.p_octavos for f in filas) == pytest.approx(16.0)
    assert sum(f.p_final for f in filas) == pytest.approx(2.0)
    assert Equipo("Uzbekistan") in {f.equipo for f in filas[:3]}  # el de mayor rating de juguete


def test_recorrido_real_del_mundial_2026() -> None:
    """RF-014: la llave real se reconstruye del dataset (con penales y tercer puesto)."""
    jugados = cargar_partidos_jugados(Path("data/raw/international_results.csv"))
    llave = jugados[(jugados["torneo"] == _TORNEO.competicion) & (jugados["fecha"] > _FIN_GRUPOS)]
    partidos = [
        Partido(Equipo(loc), Equipo(vis), f, TipoSede(s), int(gl), int(gv))
        for f, loc, vis, s, gl, gv in llave[
            [
                "fecha",
                "equipo_local",
                "equipo_visitante",
                "tipo_sede",
                "goles_local",
                "goles_visitante",
            ]
        ].itertuples(index=False, name=None)
    ]
    assert len(partidos) == 32  # 31 de la llave + tercer puesto
    real = recorrido_real(
        _TORNEO, partidos, cargar_definiciones_por_penales(Path("data/raw/shootouts.csv"))
    )
    assert real.campeon == Equipo("Spain")
    assert real.finalistas == (Equipo("Argentina"), Equipo("Spain"))
    assert len(real.clasificados) == 32
    assert len(real.participantes["cuartos"]) == 8
