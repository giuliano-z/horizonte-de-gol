# Spec RF-020 y RF-021 — Clubes argentinos en la web
*Módulo: Construir · Fecha: 2026-12-11 · Dueño: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [SRS v1.3 §3.3](../F1_srs.md) · [ADR-013](../F2_adr/ADR-013-modelo-de-clubes.md)*

## Para qué
Que la web tenga una predicción publicada antes de la final del Clausura 2026 (River Plate vs
Rosario Central, sábado 12/12) y, después, poder contar "acertamos o no" con un partido que a la
gente le importa.

## Requisitos (EARS)
Los requisitos completos están en el SRS v1.3 (RF-020 y RF-021). Esta spec fija cómo se cumplen:
- **R1:** (enmendado el 2026-12-28, ADR-014) `horizonte-de-gol datos importar-futbol-argentino ORIGEN` convierte los CSV de
  futbol-argentino-data al esquema de martj42 (solo resultados) en `data/raw/clubes/argentina.csv`.
- **R2:** `config/clubes.yaml` = `default.yaml` con K=16 y ventaja local 60 (ADR-013).
- **R3:** `probabilidades_eliminacion(noventa, alargue)` devuelve los cinco desenlaces y
  `pasa_local`/`pasa_visitante`; `simulador._p_elimina` la usa.
- **R4:** `/clubes/{slug}` muestra P(campeón), P(90'), goles esperados, 5 marcadores, los cinco
  desenlaces, tabla por nivel marcando el que se usa (0+1), últimos 6 cruces y la confiabilidad
  (aciertos del modelo retro en la temporada).
- **R5:** `/clubes` muestra los destacados, las métricas de la temporada y el ranking de clubes
  activos en los últimos 365 días.
- **R6:** el inicio muestra en vitrina el próximo destacado de eliminación (sin resultado y con fecha ≥
  "datos hasta" del modelo de clubes); si no hay, el partido entre los dos primeros del ranking.
- **R7:** nombres de clubes en castellano solo para mostrar (`web/nombres.py`).
- **R8:** el Dockerfile genera los artefactos de clubes (actual y retro 2026-01-01) en el build.

## Comportamiento no deseado (obligatorio)
- **N1:** SI el CSV de origen tiene columnas faltantes, nulos, goles negativos o no enteros,
  fechas ilegibles, un equipo contra sí mismo o partidos duplicados, ENTONCES la importación
  falla con `FutbolArgentinoInvalidoError`.
- **N2:** SI `destacados.yaml` no cumple el esquema (campo extra o faltante, sede inválida, hora
  mal escrita, fuente no https, slug repetido), ENTONCES la web no arranca
  (`DestacadosInvalidosError`).
- **N3:** SI un club de un destacado no tiene rating, ENTONCES la web no arranca y el error
  nombra el club.
- **N4:** SI el corte del modelo de clubes retro no es anterior al del actual, ENTONCES la web
  no arranca.
- **N5:** SI falta el dataset o un artefacto de clubes, ENTONCES la web no arranca.
- **N6:** SI el slug no existe, ENTONCES 404 genérico.

## Fuera de alcance
Fixture automático por API, Champions y Libertadores, altitud y clima, registrar el resultado
del destacado como acierto.

## Verificación
Tests unitarios de importación, destacados y eliminación (con Hypothesis: los desenlaces suman
1); e2e de `/clubes`, `/clubes/{slug}`, vitrina y errores de arranque; job de CI "imagen" pide
`/clubes/final-clausura-2026`.
