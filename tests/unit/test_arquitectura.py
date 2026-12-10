"""Constitucion §1 / ADR-006: el dominio no importa capas externas ni hace I/O."""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src"
DOMINIO = SRC / "horizonte_de_gol" / "domain"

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
    "sys",
    "os",
    "io",
    "pickle",
    "shutil",
    "subprocess",
)
_LLAMADAS_IO = {
    "open",
    "print",
    "read_csv",
    "to_csv",
    "read_text",
    "write_text",
    "read_bytes",
    "write_bytes",
    "read_json",
    "to_json",
    "read_parquet",
    "to_parquet",
    "load",
    "save",
    "loadtxt",
    "savetxt",
}


def _modulos_dominio() -> list[Path]:
    return sorted(DOMINIO.rglob("*.py"))


def _paquete(modulo: Path) -> list[str]:
    """Paquete al que pertenece el modulo, como lista de partes."""
    partes = list(modulo.relative_to(SRC).with_suffix("").parts)
    return partes[:-1]


def _imports(arbol: ast.Module, modulo: Path) -> list[str]:
    """Nombres absolutos importados; los imports relativos se resuelven."""
    nombres: list[str] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            nombres.extend(alias.name for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            if nodo.level == 0:
                base = nodo.module or ""
            else:
                paquete = _paquete(modulo)
                recorte = nodo.level - 1
                partes = paquete[: len(paquete) - recorte] if recorte else paquete
                base = ".".join([*partes, *([nodo.module] if nodo.module else [])])
            if nodo.module:
                nombres.append(base)
            else:
                nombres.extend(f"{base}.{alias.name}" for alias in nodo.names)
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
        for nombre in _imports(arbol, modulo)
        if any(nombre == p or nombre.startswith(p + ".") for p in _IMPORTS_PROHIBIDOS)
    ]
    assert not prohibidos, f"{modulo.name} importa {prohibidos}"


@pytest.mark.parametrize("modulo", _modulos_dominio(), ids=lambda p: str(p.relative_to(DOMINIO)))
def test_dominio_no_hace_io(modulo: Path) -> None:
    arbol = ast.parse(modulo.read_text(encoding="utf-8"))
    io = sorted(set(_llamadas(arbol)) & _LLAMADAS_IO)
    assert not io, f"{modulo.name} hace I/O: {io}"


def test_resuelve_imports_relativos() -> None:
    """Un `from ...infrastructure import x` dentro del dominio se detecta."""
    modulo = DOMINIO / "layers" / "capa0_elo" / "predictor.py"
    arbol = ast.parse("from ...infrastructure import persistence\nfrom .. import entities")
    assert _imports(arbol, modulo) == [
        "horizonte_de_gol.domain.infrastructure",
        "horizonte_de_gol.domain.layers.entities",
    ]
    arbol = ast.parse("from ....infrastructure import persistence")
    assert _imports(arbol, modulo) == ["horizonte_de_gol.infrastructure"]
