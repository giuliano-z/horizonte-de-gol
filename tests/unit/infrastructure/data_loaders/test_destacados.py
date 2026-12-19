"""cargar_destacados (RF-020): esquema estricto y errores explicitos."""

from datetime import date
from pathlib import Path

import pytest

from horizonte_de_gol.infrastructure.data_loaders.destacados import (
    DestacadosInvalidosError,
    cargar_destacados,
)

_VALIDO = """
destacados:
  - slug: final-clausura-2026
    titulo: Final del Clausura 2026
    competicion: Liga Profesional
    fecha: 2026-12-12
    hora: "19:00"
    local: River Plate
    visitante: Rosario Central
    sede: neutral
    lugar: La Plata
    eliminacion: true
    modelo: clubes
    fuente: https://ejemplo.com/nota
"""


def _archivo(tmp_path: Path, texto: str) -> Path:
    p = tmp_path / "destacados.yaml"
    p.write_text(texto, encoding="utf-8")
    return p


def test_carga_los_destacados_del_repo() -> None:
    final, trofeo = cargar_destacados(Path("data/destacados.yaml"))
    assert (final.local, final.visitante, final.sede) == (
        "River Plate",
        "Rosario Central",
        "neutral",
    )
    assert final.eliminacion
    assert final.fecha == date(2026, 12, 12)
    assert (trofeo.local, trofeo.visitante, trofeo.sede) == ("River Plate", "Belgrano", "neutral")
    assert trofeo.eliminacion
    assert trofeo.fecha == date(2026, 12, 19)


def test_carga_un_archivo_valido(tmp_path: Path) -> None:
    (d,) = cargar_destacados(_archivo(tmp_path, _VALIDO))
    assert d.slug == "final-clausura-2026"
    assert d.hora == "19:00"


@pytest.mark.parametrize(
    ("viejo", "nuevo"),
    [
        ("slug: final-clausura-2026", "slug: Final Clausura"),
        ('hora: "19:00"', 'hora: "25:00"'),
        ("visitante: Rosario Central", "visitante: River Plate"),
        ("sede: neutral", "sede: visitante"),
        ("modelo: clubes", "modelo: selecciones"),
        ("fuente: https://ejemplo.com/nota", "fuente: http://ejemplo.com/nota"),
        ("eliminacion: true", "eliminacion: true\n    extra: 1"),
    ],
)
def test_rechaza_lo_que_no_respeta_el_esquema(tmp_path: Path, viejo: str, nuevo: str) -> None:
    with pytest.raises(DestacadosInvalidosError, match="esquema"):
        cargar_destacados(_archivo(tmp_path, _VALIDO.replace(viejo, nuevo)))


def test_rechaza_slugs_repetidos(tmp_path: Path) -> None:
    repetido = _VALIDO + _VALIDO.split("destacados:\n", 1)[1]
    with pytest.raises(DestacadosInvalidosError, match="repite"):
        cargar_destacados(_archivo(tmp_path, repetido))


def test_errores_de_archivo(tmp_path: Path) -> None:
    with pytest.raises(DestacadosInvalidosError, match="no existe"):
        cargar_destacados(tmp_path / "nada.yaml")
    with pytest.raises(DestacadosInvalidosError, match="YAML"):
        cargar_destacados(_archivo(tmp_path, "destacados: [\n"))
