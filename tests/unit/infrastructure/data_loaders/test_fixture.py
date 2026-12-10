"""cargar_torneo (RNF-009, ADR-009): esquema, coherencia y errores explicitos."""

from pathlib import Path

import pytest

from horizonte_de_gol.domain.entities import Equipo, TipoSede
from horizonte_de_gol.infrastructure.data_loaders.fixture import (
    TorneoInvalidoError,
    cargar_torneo,
)

_MUNDIAL = Path("data/torneos/mundial_2026.yaml")

_MINIMO = """
nombre: Mini
competicion: Copa Mini
fecha_inicio: 2026-06-11
clasificacion:
  primeros: 2
  segundos: 2
  mejores_terceros: 0
  criterios_grupo: [puntos, sorteo]
  criterios_terceros: [puntos, sorteo]
grupos:
  A: [A1, A2]
  B: [B1, B2]
partidos_grupo:
  - {fecha: 2026-06-12, local: A1, visitante: A2, sede: local}
  - {fecha: 2026-06-12, local: B1, visitante: B2, sede: neutral}
llave:
  - {id: 1, ronda: semis, a: 1A, b: 2B}
  - {id: 2, ronda: semis, a: 1B, b: 2A, pais_sede: A1}
  - {id: 3, ronda: final, a: W1, b: W2}
"""


def _escribir(tmp_path: Path, texto: str) -> Path:
    path = tmp_path / "torneo.yaml"
    path.write_text(texto, encoding="utf-8")
    return path


def test_carga_el_mundial_2026() -> None:
    torneo = cargar_torneo(_MUNDIAL)
    assert len(torneo.grupos) == 12
    assert len(torneo.equipos) == 48
    assert len(torneo.partidos_grupo) == 72
    assert len(torneo.llave) == 31
    assert torneo.criterio.mejores_terceros == 8
    assert torneo.competicion == "FIFA World Cup"
    assert torneo.grupo_de(Equipo("Argentina")) == "J"
    assert torneo.llave[-1].ronda == "final"


def test_carga_un_torneo_minimo(tmp_path: Path) -> None:
    torneo = cargar_torneo(_escribir(tmp_path, _MINIMO))
    assert torneo.partidos_grupo[0].tipo_sede is TipoSede.LOCAL
    assert torneo.llave[1].pais_sede == "A1"
    assert torneo.criterios_grupo == ("puntos", "sorteo")


def test_archivo_inexistente(tmp_path: Path) -> None:
    with pytest.raises(TorneoInvalidoError, match="No existe"):
        cargar_torneo(tmp_path / "no.yaml")


@pytest.mark.parametrize(
    ("reemplazo", "mensaje"),
    [
        (("nombre: Mini", "nombre: Mini\nextra: 1"), "extra"),
        (("sede: local", "sede: casa"), "sede"),
        (("fecha_inicio: 2026-06-11", "fecha_inicio: ayer"), "fecha_inicio"),
        (("grupos:", "grupos: [\n"), "Torneo invalido"),
        (("visitante: A2", "visitante: B2"), "mismo grupo"),
        (("criterios_grupo: [puntos, sorteo]", "criterios_grupo: [puntos]"), "sorteo"),
        (("a: W1, b: W2", "a: W1, b: W7"), "anterior"),
    ],
)
def test_torneo_invalido(tmp_path: Path, reemplazo: tuple[str, str], mensaje: str) -> None:
    texto = _MINIMO.replace(*reemplazo)
    with pytest.raises(TorneoInvalidoError, match=mensaje):
        cargar_torneo(_escribir(tmp_path, texto))
