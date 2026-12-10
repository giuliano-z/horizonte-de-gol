# Horizonte de Gol

Motor de predicción de fútbol de selecciones por capas (Elo, Dixon-Coles, factores circunstanciales, Monte Carlo) con CLI y, desde la v1.2 del SRS, una web pública gratuita. Proyecto personal de portfolio: sin apuestas y sin monetización.

## Dónde está cada cosa
- Estado, última sesión y próximo paso: [docs/estado.md](docs/estado.md) (fuente única).
- Requisitos: [docs/F1_srs.md](docs/F1_srs.md). Decisiones: [docs/F2_adr/](docs/F2_adr/). Principios: [docs/constitucion.md](docs/constitucion.md). Glosario: [docs/glosario.md](docs/glosario.md).
- Specs por RF (EARS): `docs/specs/RF-NNN-slug.md`.

## Comandos
- `uv sync` instala todo (lockfile). `uv run pytest -q` corre los tests.
- `uv run ruff check . && uv run ruff format --check . && uv run mypy src tests` es lo mismo que corre CI.
- `uv run horizonte-de-gol --help` lista la CLI.

## Arquitectura (no negociable, ver constitución)
- `domain/` no hace I/O ni importa `infrastructure/`, `cli/`, Pydantic ni frameworks web. Recibe datos y devuelve datos.
- `infrastructure/` lee y escribe (CSV, JSON, YAML) y mapea a entidades del dominio.
- `cli/` (y la web) es el composition root: carga artefactos con infraestructura y arma el dominio.
- Errores explícitos: nunca se baja un `raise` a un warning ni un parámetro obligatorio a opcional con default para "que ande".

## GZSM
- Metodología: GZSM 2.0, módulo Construir. Por RF: E1 Entender → E2 Especificar (EARS + "Comportamiento no deseado") → E3 Construir (TDD) → E4 Revisar.
- Toda spec lleva requisitos EARS y la sección "Comportamiento no deseado": SI [situación no deseada], ENTONCES el sistema [respuesta].
- Las decisiones de arquitectura van a `docs/F2_adr/ADR-NNN-slug.md`, con señal de cambio.
- Toda sesión cierra actualizando `docs/estado.md`.
- Enlaces entre documentos del repo: Markdown relativo, nunca `[[ ]]`.
- **Excepción de este repo (decidida por Giuliano el 2026-12-10, modo autónomo):** el agente commitea, pushea y abre un PR por RF, y lo mergea él mismo cuando CI está verde, lint y tipos están limpios y un agente revisor aparte (sin el contexto de quien escribió el código) no encontró bloqueantes. El plan gratis de GitHub no protege ramas en repos privados: la regla la cumple el agente, no GitHub. Nunca `git add .`. Nunca publica fuera del repo (deploys, redes, registros) sin el OK de Giuliano.
