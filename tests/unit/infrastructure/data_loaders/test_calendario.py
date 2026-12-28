"""Carga del calendario de los pronosticos automaticos (RF-023)."""

import hashlib
from collections import Counter
from pathlib import Path

import pytest

from horizonte_de_gol.domain.pronosticos.calendario import Fase
from horizonte_de_gol.infrastructure.data_loaders.calendario import (
    CalendarioInvalidoError,
    cargar_calendario,
    cargar_calendarios,
)
from horizonte_de_gol.infrastructure.data_loaders.futbol_argentino import (
    CLUBES,
    cargar_partidos_fuente,
)

APERTURA = Path("data/pronosticos/apertura-2027.yaml")


def test_el_apertura_2027_esta_completo() -> None:
    torneo = cargar_calendario(APERTURA, CLUBES)
    cruces = [c for t in torneo.tandas for c in t.cruces]
    assert [len(t.cruces) for t in torneo.tandas] == [15] * 15
    assert len({c.pareja for c in cruces}) == 225
    assert set(Counter(c.local for c in cruces).values()) == {7, 8}
    assert len({club for c in cruces for club in c.pareja}) == 30


def test_la_config_de_clubes_es_la_que_fija_el_torneo() -> None:
    """R4: si esto falla, cambio la config en medio del torneo."""
    torneo = cargar_calendario(APERTURA, CLUBES)
    assert hashlib.sha256(Path("config/clubes.yaml").read_bytes()).hexdigest() == (
        torneo.config_sha256
    )


def test_la_referencia_historica_sale_del_dataset() -> None:
    partidos = [
        p
        for p in cargar_partidos_fuente(Path("data/raw/clubes/argentina.csv"))
        if 2021 <= p.fecha.year <= 2025
    ]
    referencia = cargar_calendario(APERTURA, CLUBES).referencia_historica
    locales = sum(p.goles_local > p.goles_visitante for p in partidos)
    empates = sum(p.goles_local == p.goles_visitante for p in partidos)
    assert referencia.p_w == locales / len(partidos)
    assert referencia.p_d == empates / len(partidos)


def _con(tmp_path: Path, viejo: str, nuevo: str) -> Path:
    texto = APERTURA.read_text(encoding="utf-8")
    assert viejo in texto
    path = tmp_path / "torneo.yaml"
    path.write_text(texto.replace(viejo, nuevo, 1), encoding="utf-8")
    return path


def test_resultados_y_exclusiones_cargados_a_mano(tmp_path: Path) -> None:
    partido = "{tanda: fecha-01, partido: [Huracán, Banfield], fuente: 'https://afa.com.ar/x'"
    path = _con(
        tmp_path,
        "resultados: []\nexcluidos: []",
        f"resultados:\n  - {partido}, fecha: 2027-01-24, goles: [2, 1], detalle: a mano}}\n"
        f"excluidos:\n  - {partido}, motivo: por escritorio}}",
    )
    torneo = cargar_calendario(path, CLUBES)
    assert (torneo.resultados[0].goles_local, torneo.resultados[0].detalle) == (2, "a mano")
    assert torneo.excluidos[0].motivo == "por escritorio"
    assert torneo.tandas[0].fase is Fase.ZONAS


@pytest.mark.parametrize(
    ("viejo", "nuevo", "mensaje"),
    [
        ("[Huracán, Banfield]", "[Huracan, Banfield]", "desconocidos.*Huracan"),
        ("nombre: Fecha 1\n", "nombre: Fecha 1\n    extra: 1\n", "extra"),
        ("fecha: 2027-01-24", "fecha: 2028-01-24", "en orden"),
        ("tandas:", "tandas: [", "invalido"),
    ],
)
def test_rechaza_calendarios_invalidos(
    tmp_path: Path, viejo: str, nuevo: str, mensaje: str
) -> None:
    with pytest.raises(CalendarioInvalidoError, match=mensaje):
        cargar_calendario(_con(tmp_path, viejo, nuevo), CLUBES)


def test_carpeta_de_calendarios(tmp_path: Path) -> None:
    assert [t.id for t in cargar_calendarios(APERTURA.parent, CLUBES)] == ["apertura-2027"]
    with pytest.raises(CalendarioInvalidoError, match="no hay calendarios"):
        cargar_calendarios(tmp_path, CLUBES)
    with pytest.raises(CalendarioInvalidoError, match="no existe"):
        cargar_calendario(tmp_path / "x.yaml", CLUBES)
    for nombre in ("a", "b"):
        (tmp_path / f"{nombre}.yaml").write_bytes(APERTURA.read_bytes())
    with pytest.raises(CalendarioInvalidoError, match="mismo id"):
        cargar_calendarios(tmp_path, CLUBES)
