#!/usr/bin/env bash
# Corrida diaria del registro, parte de escritura (ADR-015): pasa lo calculado a una copia
# recien bajada de la rama y hace el commit. No hace push.
# Uso: scripts/registro_publicar.sh <calculado> <copia-de-la-rama> [ahora]
# Falla sin commitear si algo toca un pronostico existente (N2), si hay mas de una tanda nueva, si
# aparece un archivo que no corresponde o si la tanda se calculo hace mas de 10 minutos.
set -euo pipefail

if [ "$#" -lt 2 ] || [ "$#" -gt 3 ]; then
  echo "Uso: $0 <calculado> <copia-de-la-rama> [ahora]" >&2
  exit 1
fi
CALCULADO="$1"
RAMA="$2"
AHORA="$(date -u -d "${3:-now}" +%s)"
MARGEN_SEGUNDOS=600
MAXIMO_HISTORIAL=2000000

falla() {
  echo "::error::$1" >&2
  exit 1
}

PERMITIDOS='^\./(README\.md|historial\.json|datos/argentina\.csv|pronosticos/[a-z0-9-]+/[a-z0-9-]+\.json)$'
ajenos="$(cd "$CALCULADO" && find . -name .git -prune -o \( ! -type d ! -type f -print \) -o \( -type f -print \) | grep -vE "$PERMITIDOS" || true)"
[ -z "$ajenos" ] || falla "archivos que no corresponden al registro: $ajenos"
[ -z "$(find "$CALCULADO" -name .git -prune -o -type l -print)" ] || falla "hay enlaces simbolicos"
for archivo in README.md historial.json datos/argentina.csv; do
  [ -s "$CALCULADO/$archivo" ] || falla "falta $archivo"
done
[ "$(stat -c %s "$CALCULADO/historial.json")" -le "$MAXIMO_HISTORIAL" ] || falla "historial.json supera 2 MB (N10)"

rm -rf "${RAMA:?}/pronosticos"
mkdir -p "$RAMA/datos" "$RAMA/pronosticos"
cp "$CALCULADO/README.md" "$CALCULADO/historial.json" "$RAMA/"
cp "$CALCULADO/datos/argentina.csv" "$RAMA/datos/"
[ ! -d "$CALCULADO/pronosticos" ] || cp -R "$CALCULADO/pronosticos/." "$RAMA/pronosticos/"

git -C "$RAMA" add -A -- README.md historial.json datos
[ -z "$(ls -A "$RAMA/pronosticos")" ] && [ -z "$(git -C "$RAMA" ls-files pronosticos)" ] ||
  git -C "$RAMA" add -A -- pronosticos

cambiados="$(git -C "$RAMA" diff --cached --no-renames --diff-filter=a --name-only -- pronosticos)"
[ -z "$cambiados" ] || falla "la corrida cambia pronosticos ya publicados: $cambiados"
nuevos="$(git -C "$RAMA" diff --cached --no-renames --diff-filter=A --name-only -- pronosticos)"
[ "$(printf '%s' "$nuevos" | grep -c .)" -le 1 ] || falla "mas de una tanda nueva: $nuevos"

mensaje="registro: actualizar resultados"
if [ -n "$nuevos" ]; then
  publicado="$(date -u -d "$(jq -er .publicado "$RAMA/$nuevos")" +%s)"
  demora=$((AHORA - publicado))
  if [ "$demora" -lt 0 ] || [ "$demora" -gt "$MARGEN_SEGUNDOS" ]; then
    falla "$nuevos se calculo hace $demora segundos: hay que volver a correr desde el calculo"
  fi
  mensaje="registro: publicar ${nuevos#pronosticos/}"
fi

if git -C "$RAMA" diff --cached --quiet; then
  echo "Sin cambios"
else
  git -C "$RAMA" commit -q -m "$mensaje"
  git -C "$RAMA" log -1 --stat --format='%h %cI %s'
fi
