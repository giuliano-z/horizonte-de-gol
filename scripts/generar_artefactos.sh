#!/usr/bin/env bash
# Genera los artefactos de un modelo (Elo + d, Dixon-Coles, Capa 2) en un directorio.
# Uso: scripts/generar_artefactos.sh <directorio> <fecha-corte AAAA-MM-DD> [dataset] [config]
# La web usa dos: el modelo actual (corte = dia siguiente al ultimo partido del dataset)
# y el retro (corte 2026-06-11). Ver ADR-011. El modelo de clubes pasa su dataset y su
# configuracion (ADR-013).
set -euo pipefail

if [ "$#" -lt 2 ] || [ "$#" -gt 4 ]; then
  echo "Uso: $0 <directorio> <fecha-corte> [dataset] [config]" >&2
  exit 1
fi
DIR="$1"
CORTE="$2"
DATASET="${3:-data/raw/international_results.csv}"
CONFIG="${4:-config/default.yaml}"
HDG="${HDG_CLI:-horizonte-de-gol}"

mkdir -p "$DIR"
COMUN=(--fecha-corte "$CORTE" --config "$CONFIG")
$HDG elo calcular "$DATASET" --salida "$DIR/ratings.json" "${COMUN[@]}" > /dev/null
$HDG elo calibrar --ratings "$DIR/ratings.json" --dataset "$DATASET" "${COMUN[@]}" > /dev/null
$HDG dixon-coles estimar --dataset "$DATASET" --salida "$DIR/dixon_coles.json" "${COMUN[@]}" > /dev/null
$HDG capa2 calibrar --dataset "$DATASET" --salida "$DIR/capa2.json" "${COMUN[@]}" > /dev/null
echo "Artefactos con corte $CORTE en $DIR"
