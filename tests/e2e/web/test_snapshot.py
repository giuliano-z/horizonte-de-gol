"""Precalculo de la web (RNF-010) y sus invariantes (RF-015 a RF-019)."""

import math
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from horizonte_de_gol.aplicacion.errores import ErrorDeAplicacion
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError
from horizonte_de_gol.web.configuracion import ConfiguracionWeb
from horizonte_de_gol.web.snapshot import NIVELES, SnapshotWeb, construir_snapshot


def test_fechas_de_los_dos_modelos(snapshot: SnapshotWeb) -> None:
    assert snapshot.datos_hasta_actual.isoformat() == "2026-11-18"
    assert snapshot.datos_hasta_retro.isoformat() == "2026-06-11"


@pytest.mark.parametrize("sede", ["neutral", "a", "b"])
def test_prediccion_es_distribucion_valida(snapshot: SnapshotWeb, sede: str) -> None:
    v = snapshot.predecir("Argentina", "Brazil", sede)
    for p in [v.final, *(p for _, p in v.por_nivel)]:
        assert math.isclose(p.gana_a + p.empate + p.gana_b, 1.0, abs_tol=1e-9)
    assert len(v.marcadores) == 5
    assert [m[2] for m in v.marcadores] == sorted((m[2] for m in v.marcadores), reverse=True)
    assert {f.nombre for f in v.factores} == {"forma", "h2h", "descanso"}


def test_invertir_a_y_b_invierte_las_probabilidades(snapshot: SnapshotWeb) -> None:
    """Sede "b" = B de local: tiene que dar lo mismo que pedir B vs A con sede "a"."""
    directo = snapshot.predecir("Argentina", "Brazil", "b")
    espejo = snapshot.predecir("Brazil", "Argentina", "a")
    assert math.isclose(directo.final.gana_a, espejo.final.gana_b)
    assert math.isclose(directo.final.gana_b, espejo.final.gana_a)
    assert math.isclose(directo.goles_a, espejo.goles_b)
    assert directo.marcadores == tuple((gb, ga, p) for ga, gb, p in espejo.marcadores)


def test_jugar_de_local_ayuda(snapshot: SnapshotWeb) -> None:
    neutral = snapshot.predecir("Argentina", "Brazil", "neutral")
    local = snapshot.predecir("Argentina", "Brazil", "a")
    assert local.final.gana_a > neutral.final.gana_a


def test_misma_consulta_mismo_resultado(snapshot: SnapshotWeb) -> None:
    assert snapshot.predecir("Spain", "France", "neutral") == snapshot.predecir(
        "Spain", "France", "neutral"
    )


@pytest.mark.parametrize(
    ("a", "b", "sede"),
    [("Narnia", "Brazil", "neutral"), ("Brazil", "Brazil", "neutral"), ("Brazil", "Chile", "x")],
)
def test_prediccion_invalida(snapshot: SnapshotWeb, a: str, b: str, sede: str) -> None:
    with pytest.raises(ValueError):
        snapshot.predecir(a, b, sede)


def test_ranking_solo_activas_y_ordenado(snapshot: SnapshotWeb) -> None:
    elos = [f.elo for f in snapshot.ranking]
    assert elos == sorted(elos, reverse=True)
    nombres = {f.equipo for f in snapshot.ranking}
    assert "Yugoslavia" not in nombres  # dejo de existir: no esta activa
    assert {"Argentina", "Spain", "Brazil"} <= nombres
    assert set(snapshot.activas) == nombres


def test_retro_marca_al_campeon_real(snapshot: SnapshotWeb) -> None:
    assert snapshot.real.campeon.nombre == "Spain"
    for nivel in NIVELES:
        retro = snapshot.retro[nivel]
        assert len(retro.filas) == 48
        campeones = [f.equipo for f in retro.filas if f.ronda_real == "campeon"]
        assert campeones == ["Spain"]
        assert sum(f.p_campeon for f in retro.filas) == pytest.approx(1.0)


def test_historial_es_fuera_de_muestra(snapshot: SnapshotWeb) -> None:
    h = snapshot.historial
    assert h.desde == snapshot.datos_hasta_retro
    assert all(p.fecha >= h.desde for p in h.ultimos)
    assert 0 < h.aciertos < h.n_partidos
    assert h.log_loss < h.log_loss_uniforme
    assert h.n_partidos == snapshot.backtest.n_partidos


def test_no_arranca_si_falta_un_artefacto(config_web: ConfiguracionWeb) -> None:
    vacia = replace(config_web, artefactos_actual=config_web.artefactos_actual / "no-existe")
    with pytest.raises(ArtefactoNoDisponibleError):
        construir_snapshot(vacia)


def test_no_arranca_si_el_modelo_retro_vio_el_torneo(config_web: ConfiguracionWeb) -> None:
    """Constitucion §7: la retro con un modelo que vio el Mundial seria trampa."""
    tramposa = replace(config_web, artefactos_retro=config_web.artefactos_actual)
    with pytest.raises(ValueError, match="vio datos del torneo"):
        construir_snapshot(tramposa)


def test_no_arranca_si_los_cortes_del_modelo_retro_no_coinciden(
    config_web: ConfiguracionWeb, tmp_path: Path
) -> None:
    """El historial de aciertos arranca en el corte: Capa 2 no puede haber visto mas que el Elo."""
    mezcla = tmp_path / "mezcla"
    shutil.copytree(config_web.artefactos_retro, mezcla)
    shutil.copy(config_web.artefactos_actual / "capa2.json", mezcla / "capa2.json")
    with pytest.raises(ValueError, match="fechas de corte distintas"):
        construir_snapshot(replace(config_web, artefactos_retro=mezcla))


def test_no_arranca_sin_penales(config_web: ConfiguracionWeb) -> None:
    sin_penales = replace(config_web, penales=config_web.penales.with_name("no-existe.csv"))
    with pytest.raises(ErrorDeAplicacion, match="penales"):
        construir_snapshot(sin_penales)
