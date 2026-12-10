"""Escritura atomica de JSON (tempfile + rename) compartida por los stores."""

import json
import tempfile
from pathlib import Path
from typing import Any


def escribir_json_atomico(path: Path, datos: dict[str, Any]) -> None:
    """Escribe el JSON completo o nada: nunca deja un archivo a medio escribir."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as tmp:
        json.dump(datos, tmp, indent=2, ensure_ascii=False)
        tmp_path = Path(tmp.name)
    tmp_path.replace(path)


def leer_json(path: Path) -> dict[str, Any]:
    """Lee un JSON objeto; FileNotFoundError con la ruta si no existe."""
    if not path.exists():
        raise FileNotFoundError(f"Archivo no encontrado: {path}")
    datos = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(datos, dict):
        raise ValueError(f"{path} no contiene un objeto JSON")
    return datos
