"""Constitucion §1 / ADR-006: el dominio no importa capas externas ni hace I/O."""

import ast
from pathlib import Path

import pytest

DOMINIO = Path(__file__).resolve().parents[2] / "src" / "horizonte_de_gol" / "domain"

_IMPORTS_PROHIBIDOS = (
    "horizonte_de_gol.infrastructure",
    "horizonte_de_gol.cli",
    "horizonte_de_gol.web",
    "pydantic",
    "yaml",
    "typer",
    "fastapi",
    "json",
    "pathlib",
    "tempfile",
)
_LLAMADAS_IO = {"open", "read_csv", "to_csv", "read_text", "write_text", "read_json", "to_json"}


def _modulos_dominio() -> list[Path]:
    return sorted(DOMINIO.rglob("*.py"))


def _imports(arbol: ast.Module) -> list[str]:
    nombres: list[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            nombres.extend(alias.name for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module:
            nombres.append(nodo.module)
    return nombres


def _llamadas(arbol: ast.Module) -> list[str]:
    nombres: list[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Call):
            func = nodo.func
            if isinstance(func, ast.Name):
                nombres.append(func.id)
            elif isinstance(func, ast.Attribute):
                nombres.append(func.attr)
    return nombres


def test_hay_modulos_de_dominio() -> None:
    assert len(_modulos_dominio()) > 10


@pytest.mark.parametrize("modulo", _modulos_dominio(), ids=lambda p: str(p.relative_to(DOMINIO)))
def test_dominio_no_importa_capas_externas(modulo: Path) -> None:
    arbol = ast.parse(modulo.read_text(encoding="utf-8"))
    prohibidos = [
        nombre
        for nombre in _imports(arbol)
        if any(nombre == p or nombre.startswith(p + ".") for p in _IMPORTS_PROHIBIDOS)
    ]
    assert not prohibidos, f"{modulo.name} importa {prohibidos}"


@pytest.mark.parametrize("modulo", _modulos_dominio(), ids=lambda p: str(p.relative_to(DOMINIO)))
def test_dominio_no_hace_io(modulo: Path) -> None:
    arbol = ast.parse(modulo.read_text(encoding="utf-8"))
    io = sorted(set(_llamadas(arbol)) & _LLAMADAS_IO)
    assert not io, f"{modulo.name} hace I/O: {io}"
