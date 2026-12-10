#!/usr/bin/env bash
# Genera los artefactos de un modelo (Elo + d, Dixon-Coles, Capa 2) en un directorio.
# Uso: scripts/generar_artefactos.sh <directorio> <fecha-corte AAAA-MM-DD>
# La web usa dos: el modelo actual (corte = dia siguiente al ultimo partido del dataset)
# y el retro (corte 2026-06-11). Ver ADR-011.
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "Uso: $0 <directorio> <fecha-corte>" >&2
  exit 1
fi
DIR="$1"
CORTE="$2"
HDG="${HDG_CLI:-horizonte-de-gol}"

mkdir -p "$DIR"
$HDG elo calcular --salida "$DIR/ratings.json" --fecha-corte "$CORTE" > /dev/null
$HDG elo calibrar --ratings "$DIR/ratings.json" --fecha-corte "$CORTE" > /dev/null
$HDG dixon-coles estimar --salida "$DIR/dixon_coles.json" --fecha-corte "$CORTE" > /dev/null
$HDG capa2 calibrar --salida "$DIR/capa2.json" --fecha-corte "$CORTE" > /dev/null
echo "Artefactos con corte $CORTE en $DIR"
