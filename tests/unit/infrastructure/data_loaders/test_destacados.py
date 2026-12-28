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
    assert final.resultado is not None and trofeo.resultado is not None
    assert (final.resultado.goles_local, final.resultado.goles_visitante) == (0, 0)
    assert final.resultado.gana == trofeo.resultado.gana == "local"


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


def _con_penales(local: str, visitante: str) -> str:
    return (
        _VALIDO.rstrip("\n")
        + "\n    penales:\n      fuente: https://ejemplo.com\n"
        + "      local:\n"
        + local
        + "      visitante:\n"
        + visitante
    )


_CINCO = "".join(f"        - {{nombre: J{i}, convertidos: 1, pateados: 2}}\n" for i in range(5))


def test_carga_los_pateadores(tmp_path: Path) -> None:
    (d,) = cargar_destacados(_archivo(tmp_path, _con_penales(_CINCO, _CINCO)))
    assert d.penales is not None
    assert len(d.penales.local) == 5 and d.penales.local[0].pateados == 2


def test_rechaza_lado_con_cuatro_pateadores(tmp_path: Path) -> None:
    cuatro = "".join(_CINCO.splitlines(keepends=True)[:4])
    with pytest.raises(DestacadosInvalidosError, match="esquema"):
        cargar_destacados(_archivo(tmp_path, _con_penales(cuatro, _CINCO)))


def test_rechaza_mas_goles_que_tiros(tmp_path: Path) -> None:
    malo = _CINCO.replace("convertidos: 1, pateados: 2", "convertidos: 3, pateados: 2", 1)
    with pytest.raises(DestacadosInvalidosError, match="esquema"):
        cargar_destacados(_archivo(tmp_path, _con_penales(malo, _CINCO)))


_RESULTADO = """    resultado:
      goles_local: 2
      goles_visitante: 1
      gana: local
      fuente: https://ejemplo.com/cronica
"""


def test_carga_el_resultado(tmp_path: Path) -> None:
    (d,) = cargar_destacados(_archivo(tmp_path, _VALIDO + _RESULTADO))
    assert d.resultado is not None
    assert (d.resultado.goles_local, d.resultado.goles_visitante, d.resultado.gana) == (
        2,
        1,
        "local",
    )


@pytest.mark.parametrize(
    ("viejo", "nuevo"),
    [
        ("goles_local: 2", "goles_local: -2"),
        ("gana: local", "gana: visitante"),
        ("      gana: local\n", ""),
        ("fuente: https://ejemplo.com/cronica", "fuente: ejemplo"),
    ],
)
def test_rechaza_resultados_incoherentes(tmp_path: Path, viejo: str, nuevo: str) -> None:
    with pytest.raises(DestacadosInvalidosError, match="esquema"):
        cargar_destacados(_archivo(tmp_path, _VALIDO + _RESULTADO.replace(viejo, nuevo)))
