# ADR-005 — Dataset histórico: resultados internacionales de martj42 (CC0), versionado en el repo

*Fecha: 2026-12-10 · Estado: aceptado · Decide: Claude (modo autónomo, ver [estado](../estado.md))*
*Relacionado: [SRS §6](../F1_srs.md) · [ADR-003](ADR-003-stack-computo-config-cli-persistencia.md)*

## Contexto
El SRS (§6) pide datasets históricos offline, sin API keys, y RNF-006 pide que el repo
se pueda instalar y correr sin pasos manuales "con datasets de ejemplo incluidos". Hasta
hoy el CSV vivía fuera del repo (`data/raw/` estaba en `.gitignore`), así que los tests de
integración de RF-001/002 no corrían en CI y cada clon tenía que bajarlo a mano.

## Decisión
Usar `results.csv` y `shootouts.csv` del repositorio público
[martj42/international_results](https://github.com/martj42/international_results)
(el mismo dataset que publica Kaggle como "International football results from 1872"),
**commiteados** en `data/raw/` (`results.csv` se guarda renombrado como `international_results.csv`, el nombre que ya usaba el código) con su hash SHA-256 en `data/raw/SHA256SUMS`, que CI verifica.

| Archivo | Filas | Contenido |
|---|---|---|
| `international_results.csv` | 50.093 | Partidos de selecciones masculinas desde 1872-11-30 hasta 2026-11-17, incluido el Mundial 2026 completo (104 partidos) |
| `shootouts.csv` | 734 | Definiciones por penales (ganador y primer pateador) |

Licencia: **CC0 1.0** (dominio público). Se puede redistribuir, modificar y usar sin atribución
obligatoria; igual se cita la fuente en el README y en la web por honestidad.

Descarga: 2026-12-10. Actualizar el dataset = reemplazar los CSV, regenerar `SHA256SUMS`
y anotarlo en el CHANGELOG. La web (SRS v1.2) lo hará con una tarea programada.

## Alternativas consideradas
- **No versionar y bajar con un script:** rompe "100% offline" y deja a CI dependiendo de la red.
- **OpenFootball / EloRatings.net:** OpenFootball tiene cobertura despareja de amistosos y
  EloRatings.net no publica una licencia clara de reuso.
- **APIs (football-data.org, API-Football):** requieren key y quedan fuera del MVP (SRS §6).

## Consecuencias
- Clonar el repo alcanza para correr todo, tests de integración incluidos (RNF-006).
- El repo pesa unos 3,8 MB más; cada actualización del dataset agrega un diff de ese orden.
- Los nombres de selecciones son los del dataset (en inglés: "Argentina", "Spain",
  "United States"). La traducción para mostrar vive en la capa de presentación, nunca en el dominio.

## Señal de cambio
Que el dataset deje de mantenerse, cambie de licencia, o que el repo supere ~50 MB por
actualizaciones: ahí se pasa a Git LFS o a una descarga verificada por hash.
