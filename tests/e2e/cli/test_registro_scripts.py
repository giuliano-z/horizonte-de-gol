"""Scripts de la corrida diaria del registro (ADR-015): que puede entrar a la rama y que no."""

import json
import os
import subprocess
from pathlib import Path

import pytest

AHORA = "2027-01-21T15:05:00Z"
PUBLICADO = "2027-01-21T15:00:00Z"
FECHA_1 = "pronosticos/apertura-2027/fecha-01.json"


def _escribir(raiz: Path, **tandas: str) -> None:
    """Un calculado minimo: los tres archivos fijos y las tandas `fecha_01=<publicado>`."""
    for fijo in ("README.md", "historial.json", "datos/argentina.csv"):
        (raiz / fijo).parent.mkdir(parents=True, exist_ok=True)
        (raiz / fijo).write_text("{}\n", encoding="utf-8")
    for id_, publicado in tandas.items():
        ruta = raiz / "pronosticos" / "apertura-2027" / f"{id_.replace('_', '-')}.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps({"publicado": publicado}), encoding="utf-8")


@pytest.fixture
def calculado(tmp_path: Path) -> Path:
    raiz = tmp_path / "calculado"
    raiz.mkdir()
    _escribir(raiz, fecha_01=PUBLICADO)
    return raiz


@pytest.fixture
def rama(tmp_path: Path) -> Path:
    raiz = tmp_path / "rama"
    subprocess.run(["git", "init", "-q", "-b", "registro", str(raiz)], check=True)
    return raiz


def _publicar(calculado: Path, rama: Path, ahora: str = AHORA) -> subprocess.CompletedProcess[str]:
    identidad = {
        f"GIT_{rol}_{campo}": valor
        for rol in ("AUTHOR", "COMMITTER")
        for campo, valor in (("NAME", "t"), ("EMAIL", "t@example.com"))
    }
    sin_firma = {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "commit.gpgsign",
        "GIT_CONFIG_VALUE_0": "false",
    }
    return subprocess.run(
        ["scripts/registro_publicar.sh", str(calculado), str(rama), ahora],
        env=os.environ | identidad | sin_firma,
        capture_output=True,
        text=True,
        check=False,
    )


def _mensajes(rama: Path) -> list[str]:
    r = subprocess.run(
        ["git", "-C", str(rama), "log", "--format=%s"], capture_output=True, text=True, check=False
    )
    return r.stdout.splitlines()


def test_primera_publicacion_y_segunda_corrida_sin_cambios(calculado: Path, rama: Path) -> None:
    primera = _publicar(calculado, rama)
    assert primera.returncode == 0, primera.stderr
    assert _mensajes(rama) == ["registro: publicar apertura-2027/fecha-01.json"]
    segunda = _publicar(calculado, rama)
    assert (segunda.returncode, segunda.stdout) == (0, "Sin cambios\n")
    (calculado / "historial.json").write_text('{"a": 1}\n', encoding="utf-8")
    assert _publicar(calculado, rama).returncode == 0
    assert _mensajes(rama)[0] == "registro: actualizar resultados"


def test_sin_ninguna_tanda_publica_los_datos(tmp_path: Path, rama: Path) -> None:
    _escribir(tmp_path / "vacio")
    assert _publicar(tmp_path / "vacio", rama).returncode == 0
    assert _mensajes(rama) == ["registro: actualizar resultados"]


@pytest.mark.parametrize("cambio", ["modificar", "borrar", "borrar todo"])
def test_no_deja_tocar_un_pronostico_publicado(calculado: Path, rama: Path, cambio: str) -> None:
    assert _publicar(calculado, rama).returncode == 0
    if cambio == "modificar":
        (calculado / FECHA_1).write_text("{}", encoding="utf-8")
    else:
        (calculado / FECHA_1).unlink()
        if cambio == "borrar":
            _escribir(calculado, fecha_02=PUBLICADO)
    r = _publicar(calculado, rama)
    assert r.returncode == 1
    assert f"ya publicados: {FECHA_1}" in r.stderr
    assert len(_mensajes(rama)) == 1


def test_una_sola_tanda_por_corrida(calculado: Path, rama: Path) -> None:
    _escribir(calculado, fecha_02=PUBLICADO)
    r = _publicar(calculado, rama)
    assert r.returncode == 1
    assert "mas de una tanda" in r.stderr


@pytest.mark.parametrize("ahora", ["2027-01-21T15:10:01Z", "2027-01-21T14:59:59Z"])
def test_no_publica_una_tanda_calculada_hace_rato(calculado: Path, rama: Path, ahora: str) -> None:
    r = _publicar(calculado, rama, ahora)
    assert r.returncode == 1
    assert "volver a correr" in r.stderr
    assert _mensajes(rama) == []


@pytest.mark.parametrize(
    "ruta", [".github/workflows/x.yml", "pronosticos/x.json", "pronosticos/a/b/c.json", "x.sh"]
)
def test_rechaza_archivos_que_no_son_del_registro(calculado: Path, rama: Path, ruta: str) -> None:
    (calculado / ruta).parent.mkdir(parents=True, exist_ok=True)
    (calculado / ruta).write_text("x", encoding="utf-8")
    r = _publicar(calculado, rama)
    assert r.returncode == 1
    assert "no corresponden" in r.stderr


def test_rechaza_enlaces_simbolicos_y_un_historial_gigante(calculado: Path, rama: Path) -> None:
    (calculado / "historial.json").write_text("x" * 2_000_001, encoding="utf-8")
    assert "supera 2 MB" in _publicar(calculado, rama).stderr
    (calculado / "historial.json").unlink()
    (calculado / "historial.json").symlink_to("/etc/hostname")
    r = _publicar(calculado, rama)
    assert r.returncode == 1
    assert "simbolicos" in r.stderr
