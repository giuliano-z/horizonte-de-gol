"""Filtros de presentacion: banderas y frecuencias."""

from pathlib import Path

import pytest

from horizonte_de_gol.web import banderas
from horizonte_de_gol.web.app import _bandera, _veces_en_100

CARPETA = Path(banderas.__file__).parent / "estaticos" / "banderas"


def test_cada_codigo_tiene_su_archivo() -> None:
    faltan = sorted(c for c in banderas.CODIGOS.values() if not (CARPETA / f"{c}.svg").exists())
    assert faltan == []


def test_no_hay_archivos_de_bandera_sin_uso() -> None:
    usados = set(banderas.CODIGOS.values())
    sobran = sorted(p.stem for p in CARPETA.glob("*.svg") if p.stem not in usados)
    assert sobran == []


def test_las_banderas_no_traen_scripts_ni_recursos_externos() -> None:
    for archivo in CARPETA.glob("*.svg"):
        texto = archivo.read_text(encoding="utf-8").lower()
        assert "<script" not in texto, archivo.name
        assert 'href="http' not in texto, archivo.name


def test_equipo_sin_bandera_no_genera_imagen() -> None:
    assert str(_bandera("Basque Country")) == ""
    assert str(_bandera("Taiwan")) == ""


def test_bandera_escapa_la_clase() -> None:
    assert 'class="&lt;x&gt;"' in str(_bandera("Argentina", "<x>"))


@pytest.mark.parametrize(
    ("p", "esperado"),
    [
        (0.0, "menos de una vez"),
        (0.004, "menos de una vez"),
        (0.01, "una vez"),
        (0.385, "unas 38 veces"),
        (0.996, "más de 99 veces"),
        (1.0, "más de 99 veces"),
    ],
)
def test_veces_en_100(p: float, esperado: str) -> None:
    assert _veces_en_100(p) == esperado
