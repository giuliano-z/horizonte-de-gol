"""Imprime el dia siguiente al ultimo partido jugado del dataset (corte del modelo actual)."""

import csv
import sys
from datetime import date, timedelta
from pathlib import Path

RUTA = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw/international_results.csv")

with RUTA.open(encoding="utf-8", newline="") as archivo:
    jugados = [
        date.fromisoformat(fila["date"])
        for fila in csv.DictReader(archivo)
        if fila["home_score"] not in ("", "NA")
    ]
if not jugados:
    sys.exit(f"{RUTA} no tiene partidos jugados")
print((max(jugados) + timedelta(days=1)).isoformat())
