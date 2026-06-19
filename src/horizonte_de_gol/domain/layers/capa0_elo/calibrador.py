"""Calibrador del parametro d (draw propensity) sobre training set. RF-002.

Calibracion rolling: los ratings usados para evaluar cada partido del training
son los vigentes ANTES de ese partido, no los finales. Reconstruye la
secuencia de ratings como lo haria EstimadorElo, pero guardando las tuplas
(r_A, r_B, sede, resultado) con los ratings previos a cada partido.

Luego optimiza d minimizando negative log-loss sobre esas tuplas.
"""

import json
import math
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
from scipy.optimize import minimize_scalar

from horizonte_de_gol.domain.layers.capa0_elo._formulas import actualizar_elo
from horizonte_de_gol.domain.layers.capa0_elo.predictor import (
    TipoSede,
    predecir,
    predecir_con_diagnostico,
)

# Constantes de Elo (mismas que en config por defecto)
_K = 32.0
_VENTAJA_LOCAL = 100.0
_RATING_INICIAL = 1500.0


def _mapear_resultado(goles_a: int, goles_b: int) -> str:
    """Mapea (goles_a, goles_b) a 'W' (gana A), 'D' (empate) o 'L' (gana B)."""
    if goles_a > goles_b:
        return "W"
    if goles_a < goles_b:
        return "L"
    return "D"


def _sede_a_tipo_sede(tipo_sede: str) -> TipoSede:
    """Mapea el valor del CSV ('local'/'neutral') a TipoSede del predictor."""
    return "neutral" if tipo_sede == "neutral" else "local-visitante"


def _reconstruir_rolling(
    training: pd.DataFrame,
) -> list[tuple[float, float, TipoSede, str]]:
    """Reconstruye ratings rolling partido a partido.

    Para cada partido en orden cronologico, toma los ratings VIGENTES antes
    del partido (default 1500 si el equipo no aparecio antes), guarda la tupla
    (r_A, r_B, tipo_sede, resultado), y actualiza los ratings con el resultado
    real del partido.

    Esto permite testear la logica rolling sin invocar la optimizacion de d.
    """
    ratings_vigentes: dict[str, float] = {}
    tuplas: list[tuple[float, float, TipoSede, str]] = []

    for _, row in training.iterrows():
        local = str(row["home_team"])
        visitante = str(row["away_team"])
        goles_l = int(row["home_score"])
        goles_v = int(row["away_score"])
        sede_raw = str(row["neutral"]).upper()
        sede = "neutral" if sede_raw == "TRUE" else "local"

        r_A = ratings_vigentes.get(local, _RATING_INICIAL)
        r_B = ratings_vigentes.get(visitante, _RATING_INICIAL)
        resultado = _mapear_resultado(goles_l, goles_v)
        tipo_sede = _sede_a_tipo_sede(sede)

        tuplas.append((r_A, r_B, tipo_sede, resultado))

        # Actualizar Elo para el siguiente partido
        score_a = 1.0 if resultado == "W" else 0.5 if resultado == "D" else 0.0
        ventaja = _VENTAJA_LOCAL if sede == "local" else 0.0
        nuevo_a, nuevo_b = actualizar_elo(
            r_A, r_B, score_a, _K, ventaja_local=ventaja
        )
        ratings_vigentes[local] = nuevo_a
        ratings_vigentes[visitante] = nuevo_b

    return tuplas


def calibrar(
    path_csv: Path,
    path_ratings: Path,
    fecha_corte: date,
) -> dict[str, Any]:
    """Ejecuta la calibracion rolling de d sobre el training set.

    Args:
        path_csv: ruta al CSV de partidos historicos (formato Kaggle).
        path_ratings: ruta al JSON con ratings Elo (RF-001). Se reescribe
            al finalizar con el nuevo d_calibrado, preservando el resto.
        fecha_corte: fecha de corte para training (partidos con fecha <
            fecha_corte). Partidos desde fecha_corte en adelante no se usan.

    Returns:
        dict con metadata de la calibracion:
            d_calibrado, log_loss_final, n_partidos_training,
            n_partidos_clampeados, porcentaje_clampeados, iteraciones,
            fecha_corte.

    Raises:
        ValueError: si training set vacio, d_optimo fuera de [0.15, 0.50],
            o la optimizacion no converge.
    """
    # 1. Cargar JSON completo (preservar para reescribir al final)
    with open(path_ratings, encoding="utf-8") as f:
        datos_json = json.load(f)

    # 2. Cargar dataset y filtrar training
    df = pd.read_csv(path_csv)
    df["fecha"] = pd.to_datetime(df["date"]).dt.date
    training = df[df["fecha"] < fecha_corte].copy()
    if training.empty:
        raise ValueError(
            f"Training set vacio para fecha_corte={fecha_corte}. "
            f"No hay partidos antes de esa fecha."
        )
    training = training.sort_values("fecha", kind="stable", ignore_index=True)

    # 3. Reconstruccion rolling de ratings (helper compartido con tests)
    print(f"Reconstruyendo ratings rolling sobre {len(training)} partidos...",
          file=sys.stderr)
    tuplas = _reconstruir_rolling(training)
    print(f"Generadas {len(tuplas)} tuplas para optimizacion.", file=sys.stderr)

    # 4. Funcion objetivo
    def neg_log_loss(d: float) -> float:
        loss = 0.0
        for (r_A, r_B, sede, real) in tuplas:
            pred = predecir(r_A, r_B, sede, d)
            if real == "W":
                p_real = pred.p_w
            elif real == "D":
                p_real = pred.p_d
            else:
                p_real = pred.p_l
            loss -= math.log(max(p_real, 1e-15))
        return loss / len(tuplas)

    # 5. Optimizar
    print("Optimizando d con minimize_scalar (bounded)...", file=sys.stderr)
    result = minimize_scalar(neg_log_loss, bounds=(0.01, 0.99), method="bounded")
    if not result.success:
        raise RuntimeError(
            f"Optimizacion de d no convergio: {result.message}"
        )
    d_optimo = result.x

    if not (0.15 <= d_optimo <= 0.50):
        raise RuntimeError(
            f"d_optimo={d_optimo:.4f} fuera del rango esperado [0.15, 0.50]. "
            f"Posible bug en el pipeline de calibracion. "
            f"Si el training set tiene < 500 partidos, no usar calibrar() directamente: "
            f"testear componentes en aislamiento."
        )

    print(f"d_optimo={d_optimo:.6f}, log_loss={result.fun:.6f}, "
          f"iteraciones={result.nit}", file=sys.stderr)

    # 6. Contar clamps con d_optimo
    contador_clamp = 0
    for (r_A, r_B, sede, _) in tuplas:
        _, fue_clampeado = predecir_con_diagnostico(r_A, r_B, sede, d_optimo)
        if fue_clampeado:
            contador_clamp += 1

    n_total = len(tuplas)
    pct_clamp = contador_clamp / n_total * 100 if n_total > 0 else 0.0
    print(f"Partidos clampeados: {contador_clamp}/{n_total} "
          f"({pct_clamp:.2f}%)", file=sys.stderr)

    # 7. Persistir reescribiendo solo d_calibrado
    datos_json["d_calibrado"] = d_optimo
    _escribir_json_atomico(path_ratings, datos_json)

    # 8. Retornar metadata
    return {
        "d_calibrado": d_optimo,
        "log_loss_final": result.fun,
        "n_partidos_training": n_total,
        "n_partidos_clampeados": contador_clamp,
        "porcentaje_clampeados": round(pct_clamp, 2),
        "iteraciones": result.nit,
        "fecha_corte": fecha_corte.isoformat(),
    }


def _escribir_json_atomico(path: Path, datos: dict[str, Any]) -> None:
    """Escribe JSON con escritura atomica (tempfile + rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False,
        suffix=".tmp",
    ) as tmp:
        json.dump(datos, tmp, indent=2, ensure_ascii=False)
        tmp_path = Path(tmp.name)
    tmp_path.replace(path)
