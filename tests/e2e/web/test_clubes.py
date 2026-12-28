"""Modelo de clubes en la web: destacados, ranking y aciertos (RF-020, RF-021, ADR-013)."""

from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from horizonte_de_gol.web.app import _pct
from horizonte_de_gol.web.clubes import NIVEL_FINAL_CLUBES, SnapshotClubes, construir_clubes
from horizonte_de_gol.web.configuracion import ConfiguracionWeb
from horizonte_de_gol.web.destacado import CongeladoInvalidoError
from tests.e2e.web.conftest import DESTACADOS_POR_JUGAR


def test_la_final_suma_uno_en_cada_desenlace(clubes_por_jugar: SnapshotClubes) -> None:
    final = clubes_por_jugar.destacado("final-de-prueba")
    assert final is not None
    e = final.eliminacion
    assert e is not None
    assert e.a_90 + e.b_90 + e.a_alargue + e.b_alargue + e.penales == pytest.approx(1.0)
    assert e.pasa_a + e.pasa_b == pytest.approx(1.0)
    assert e.alargue == pytest.approx(final.vista.final.empate)
    # Los 90 minutos de la eliminacion son la prediccion final que muestra la barra.
    assert e.a_90 == pytest.approx(final.vista.final.gana_a)


def test_la_final_usa_el_nivel_elegido_y_es_en_cancha_neutral(
    clubes_por_jugar: SnapshotClubes,
) -> None:
    final = clubes_por_jugar.destacado("final-de-prueba")
    assert final is not None
    assert clubes_por_jugar.nivel_final == NIVEL_FINAL_CLUBES == 1
    assert final.vista.final == final.vista.por_nivel[NIVEL_FINAL_CLUBES][1]
    assert final.vista.sede == "neutral"
    assert final.congelado is None and final.acierto_90 is None and final.acierto_campeon is None
    assert clubes_por_jugar.proximo is final


def test_ultimos_cruces_vienen_del_dataset(clubes_por_jugar: SnapshotClubes) -> None:
    final = clubes_por_jugar.destacado("final-de-prueba")
    assert final is not None
    assert 0 < len(final.previos) <= 6
    assert all({c.local, c.visitante} == {"River Plate", "Rosario Central"} for c in final.previos)
    fechas = [c.fecha for c in final.previos]
    assert fechas == sorted(fechas, reverse=True)


def test_el_ranking_de_clubes_solo_tiene_activos(clubes: SnapshotClubes) -> None:
    nombres = {f.equipo for f in clubes.ranking}
    assert {"River Plate", "Rosario Central", "Boca Juniors"} <= nombres
    assert "Olimpo" not in nombres  # no juega en Primera desde hace anios
    assert [f.posicion for f in clubes.ranking] == list(range(1, len(clubes.ranking) + 1))


def test_aciertos_de_clubes_son_fuera_de_muestra(clubes: SnapshotClubes) -> None:
    t = clubes.temporada
    assert t.desde == date(2026, 1, 1)
    assert t.n_partidos > 100
    assert all(p.fecha >= t.desde for p in t.ultimos)
    assert t.log_loss < t.log_loss_uniforme


def test_pagina_del_destacado(cliente: TestClient, clubes: SnapshotClubes) -> None:
    final = clubes.destacado("final-clausura-2026")
    assert final is not None and final.eliminacion is not None
    texto = cliente.get("/clubes/final-clausura-2026").text
    assert "River Plate vs" in texto and "Rosario Central" in texto
    assert "¿Quién sale campeón?" in texto
    assert "Se define por penales" in texto
    assert _pct(final.eliminacion.penales) in texto
    assert _pct(final.eliminacion.pasa_a) in texto
    assert "Sábado 12/12" in texto
    assert final.destacado.fuente in texto
    # La fuente con la que se calculo ese pronostico, no la actual.
    assert 'href="https://www.football-data.co.uk/argentina.php"' in texto


def test_pagina_de_clubes(cliente: TestClient, clubes: SnapshotClubes) -> None:
    texto = cliente.get("/clubes").text
    assert "Ranking Elo de clubes" in texto
    assert "Newell&#39;s Old Boys" in texto or "Newell's Old Boys" in texto
    assert "/clubes/final-clausura-2026" in texto
    assert "https://github.com/rhinoah/futbol-argentino-data" in texto
    assert "https://creativecommons.org/licenses/by-sa/4.0/" in texto
    assert f"{clubes.temporada.aciertos} de {clubes.temporada.n_partidos}" in texto


@pytest.mark.parametrize(
    "url", ["/clubes/no-existe", "/clubes/FINAL", "/clubes/final-clausura-2026/x"]
)
def test_destacado_desconocido_es_404(cliente: TestClient, url: str) -> None:
    assert cliente.get(url).status_code == 404


def test_no_arranca_si_un_destacado_nombra_un_club_sin_rating(
    config_web: ConfiguracionWeb, tmp_path: Path
) -> None:
    archivo = tmp_path / "destacados.yaml"
    archivo.write_text(
        DESTACADOS_POR_JUGAR.replace("Rosario Central", "Club Inventado"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="sin rating"):
        construir_clubes(replace(config_web, destacados=archivo))


def test_no_arranca_si_el_retro_no_corta_antes(config_web: ConfiguracionWeb) -> None:
    with pytest.raises(ValueError, match="cortar antes"):
        construir_clubes(replace(config_web, artefactos_clubes_retro=config_web.artefactos_clubes))


def test_no_arranca_sin_dataset_de_clubes(config_web: ConfiguracionWeb, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="dataset de clubes"):
        construir_clubes(replace(config_web, dataset_clubes=tmp_path / "no.csv"))


def test_eliminacion_con_el_local_como_b_espeja_la_de_local_a(
    config_web: ConfiguracionWeb,
) -> None:
    # Ningún destacado usa sede "b" hoy: se prueba la rama invertida directo.
    from horizonte_de_gol.aplicacion.modelo import RutasModelo, cargar_modelo
    from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos
    from horizonte_de_gol.infrastructure.data_loaders.historico import cargar_partidos_jugados
    from horizonte_de_gol.web.clubes import _eliminacion
    from horizonte_de_gol.web.snapshot import NIVELES

    modelo = cargar_modelo(
        list(NIVELES),
        RutasModelo.en_directorio(config_web.artefactos_clubes, config_web.config_clubes),
    )
    assert modelo.ratings_hasta is not None
    historial = HistorialPartidos(
        cargar_partidos_jugados(config_web.dataset_clubes), modelo.config.capa2
    )
    fecha = modelo.ratings_hasta
    b_local = _eliminacion(modelo, historial, fecha, "River Plate", "Rosario Central", "b")
    a_local = _eliminacion(modelo, historial, fecha, "Rosario Central", "River Plate", "a")
    assert b_local.a_90 == pytest.approx(a_local.b_90)
    assert b_local.b_90 == pytest.approx(a_local.a_90)
    assert b_local.a_alargue == pytest.approx(a_local.b_alargue)
    assert b_local.b_alargue == pytest.approx(a_local.a_alargue)
    assert b_local.penales == pytest.approx(a_local.penales)
    assert b_local.pasa_a == pytest.approx(a_local.pasa_b)
    assert b_local.pasa_a + b_local.pasa_b == pytest.approx(1.0)


def test_ventanita_de_la_final_dice_quien_sale_campeon(cliente: TestClient) -> None:
    texto = cliente.get("/clubes/final-clausura-2026").text
    assert 'role="tooltip">River Plate sale campeón:' in texto


def test_la_tanda_por_pateador_reemplaza_la_moneda(
    clubes_por_jugar: SnapshotClubes,
) -> None:
    final = clubes_por_jugar.destacado("final-de-prueba")
    assert final is not None and final.tanda is not None and final.eliminacion is not None
    t, e = final.tanda, final.eliminacion
    assert t.gana_a == pytest.approx(0.5)  # los mismos pateadores de los dos lados
    assert t.campeon_a + t.campeon_b == pytest.approx(1.0)
    assert t.campeon_a == pytest.approx(e.a_90 + e.a_alargue + e.penales * t.gana_a)
    assert final.campeon_a == t.campeon_a


def test_los_destacados_jugados_muestran_lo_que_se_publico(clubes: SnapshotClubes) -> None:
    """R17: los numeros de la web antes de cada partido, no los del modelo de hoy."""
    final = clubes.destacado("final-clausura-2026")
    trofeo = clubes.destacado("trofeo-de-campeones-2026")
    assert final is not None and trofeo is not None
    f, t = final.vista.final, trofeo.vista.final
    assert [_pct(p) for p in (f.gana_a, f.empate, f.gana_b)] == [
        _pct(0.385),
        _pct(0.327),
        _pct(0.288),
    ]
    assert [_pct(p) for p in (t.gana_a, t.empate, t.gana_b)] == [
        _pct(0.481),
        _pct(0.312),
        _pct(0.207),
    ]
    assert final.campeon_a == pytest.approx(0.557, abs=5e-4)
    assert trofeo.campeon_a == pytest.approx(0.673, abs=5e-4)
    assert (final.acierto_90, final.acierto_campeon) == (False, True)
    assert (trofeo.acierto_90, trofeo.acierto_campeon) == (True, True)
    assert final.vista.datos_hasta == date(2026, 12, 7) != clubes.datos_hasta


def test_la_pagina_de_un_jugado_dice_resultado_y_congelado(cliente: TestClient) -> None:
    final = cliente.get("/clubes/final-clausura-2026").text
    assert "Resultado: River Plate 0-0 Rosario Central" in final
    assert "no fue el que pasó: falló" in final and "ganó: acertó" in final
    assert "Pronóstico congelado" in final and "11/12/2026 a las 22:42" in final
    trofeo = cliente.get("/clubes/trofeo-de-campeones-2026").text
    assert "Resultado: River Plate 4-0 Belgrano" in trofeo
    assert "19/12/2026 a las 19:07" in trofeo and "65,1 %" in trofeo
    assert "Si hay penales" in trofeo and "19/21" in trofeo
    assert "Registros de prensa" in trofeo and "toda la carrera" not in trofeo


def test_la_final_sin_pateadores_sigue_siendo_moneda(clubes_por_jugar: SnapshotClubes) -> None:
    final = clubes_por_jugar.destacado("final-sin-pateadores")
    assert final is not None and final.tanda is None and final.eliminacion is not None
    assert final.campeon_a == final.eliminacion.pasa_a


@pytest.mark.parametrize(
    ("viejo", "nuevo", "mensaje"),
    [
        ('"b": "Rosario Central"', '"b": "Belgrano"', "otro partido"),
        ("2026-12-11T22:42:36", "2026-12-12T19:00:00", "antes del partido"),
        ("2026-12-11T22:42:36-03:00", "2026-12-11T22:42:36", "antes del partido"),
        ('"puesto_a": 3', '"puesto_z": 3', "esquema"),
    ],
)
def test_no_arranca_con_un_congelado_invalido(
    config_web: ConfiguracionWeb, tmp_path: Path, viejo: str, nuevo: str, mensaje: str
) -> None:
    for original in config_web.congelados.glob("*.json"):
        texto = original.read_text(encoding="utf-8")
        if original.stem == "final-clausura-2026":
            assert viejo in texto
            texto = texto.replace(viejo, nuevo)
        (tmp_path / original.name).write_text(texto, encoding="utf-8")
    with pytest.raises(CongeladoInvalidoError, match=mensaje):
        construir_clubes(replace(config_web, congelados=tmp_path))


def test_no_arranca_si_un_jugado_no_tiene_congelado(
    config_web: ConfiguracionWeb, tmp_path: Path
) -> None:
    with pytest.raises(CongeladoInvalidoError, match="no tiene pronostico"):
        construir_clubes(replace(config_web, congelados=tmp_path))
