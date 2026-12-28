#!/usr/bin/env bash
# Corrida diaria del registro, parte de calculo (ADR-015): verifica, ingiere, publica y puntua
# sobre una copia local. No escribe en GitHub.
# Uso: scripts/registro_calcular.sh <registro> <fuente/data> <commit> <url-corrida> <archivo-fallas> [ahora]
# Si el registro no verifica, corta. Las demas fallas no frenan lo que sigue (N4, N8): quedan en
# <archivo-fallas> para que la corrida termine en error despues de publicar.
set -euo pipefail

if [ "$#" -lt 5 ] || [ "$#" -gt 6 ]; then
  echo "Uso: $0 <registro> <fuente/data> <commit> <url-corrida> <archivo-fallas> [ahora]" >&2
  exit 1
fi
REGISTRO="$1"
FUENTE="$2"
COMMIT="$3"
CORRIDA="$4"
FALLAS="$5"
AHORA=()
[ "$#" -eq 6 ] && AHORA=(--ahora "$6")
CALENDARIOS="${CALENDARIOS:-data/pronosticos}"
HDG="${HDG_CLI:-uv run --no-sync horizonte-de-gol}"
ACEPTADO=()
[ -n "${TOTAL_ACEPTADO:-}" ] && ACEPTADO=(--total-aceptado "$TOTAL_ACEPTADO")

: > "$FALLAS"

paso() {
  local salida estado=0
  salida="$($HDG registro "$@" 2>&1)" || estado=$?
  printf '%s\n' "$salida" | sed -E 's/^Aviso: /::warning::/; s/^Error: /::error::/'
  [ "$estado" -eq 0 ] || echo "$1" >> "$FALLAS"
}

# Sin .git es la primera corrida: la rama todavia no existe.
if [ -e "$REGISTRO/.git" ]; then
  $HDG registro verificar "$REGISTRO"
fi
paso ingerir "$REGISTRO" --origen "$FUENTE" "${ACEPTADO[@]}"
paso publicar "$REGISTRO" --codigo "$COMMIT" --corrida "$CORRIDA" --calendarios "$CALENDARIOS" "${AHORA[@]}"
paso puntuar "$REGISTRO" --calendarios "$CALENDARIOS" "${AHORA[@]}"
cp docs/registro/README.md "$REGISTRO/README.md"
