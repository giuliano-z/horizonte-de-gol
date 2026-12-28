# Horizonte de Gol

[![CI](https://github.com/giuliano-z/horizonte-de-gol/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/giuliano-z/horizonte-de-gol/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-2C679A)
![mypy strict](https://img.shields.io/badge/mypy-strict-2C679A)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-2C679A)](LICENSE)

**Motor de predicción de fútbol por capas, con backtesting honesto y una web pública.**
Elo, Dixon-Coles, factores circunstanciales y Monte Carlo, validados contra partidos que el
modelo no vio.

**[Ver la web →](https://web-production-3faf86b5.up.railway.app)**

> *English summary:* a layered football prediction engine (Elo with Davidson draws,
> Dixon-Coles, calibrated contextual factors and a vectorised Monte Carlo tournament
> simulator) with out-of-sample backtesting, a Typer CLI and a server-rendered FastAPI site.
> Built as a portfolio project: clean architecture, strict typing, property-based tests and CI.

![Inicio de la web](docs/img/inicio.png)

## Qué hace

- **Predice cualquier partido** de selecciones (y de la liga argentina): probabilidad de
  ganar, empatar o perder, goles esperados y marcadores más probables.
- **Simula torneos completos** 100.000 veces: grupos, mejores terceros, llave, alargue y
  penales. Un Mundial de 48 equipos tarda ~1,5 s.
- **Define partidos de copa** en 90 minutos, alargue o penales.
- **Muestra cuánto acierta**, también cuando falla: todo lo que se presenta como acierto lo
  predijo un modelo congelado antes del partido.

## Resultados fuera de muestra

Modelo congelado el 11/06/2026 (día del partido inaugural del Mundial 2026) y evaluado en lo
que se jugó después. Log-loss: más bajo es mejor; 1,099 es tirar una moneda de tres caras.

| Conjunto | Partidos | Al azar | Elo | + Dixon-Coles | + factores |
|---|---:|---:|---:|---:|---:|
| Selecciones, todos los partidos | 649 | 1,099 | 0,871 | 0,861 | **0,856** |
| Mundial 2026 | 104 | 1,099 | 0,851 | 0,851 | **0,818** |
| Mundial 2026 (aciertos) | 104 | 33 % | 65,4 % | 65,4 % | **66,3 %** |
| Liga argentina 2026 (modelo congelado el 01/01) | 510 | 1,099 | **1,053** | 1,055 | **1,053** |

España, el campeón, era la 2ª favorita del modelo, y Argentina–España, la final real, era la
final más probable.

![Retro del Mundial 2026](docs/img/mundial-2026.png)

## Cómo funciona

| Capa | Qué hace | Detalle |
|---|---|---|
| 0. Elo | Rating por equipo y G/E/P con propensión al empate calibrada (Davidson) | [ADR-006](docs/F2_adr/ADR-006-dominio-sin-io-y-artefactos.md) |
| 1. Dixon-Coles | Ataque y defensa con decaimiento temporal; el Elo hace de prior con pocos datos | [ADR-007](docs/F2_adr/ADR-007-dixon-coles-map-ventana-prior-elo.md) |
| 2. Factores | Forma, enfrentamientos previos y descanso como ajustes en logit, calibrados fuera de muestra | [ADR-008](docs/F2_adr/ADR-008-capa2-coeficientes-calibrados.md) |
| 3. Monte Carlo | Torneo completo vectorizado con NumPy, reproducible por semilla | [ADR-009](docs/F2_adr/ADR-009-montecarlo-vectorizado-llave-terceros.md) |

Cada capa se activa por configuración y se evalúa por separado
([ADR-010](docs/F2_adr/ADR-010-backtesting-partidos-y-torneo.md)): si una capa no mejora
fuera de muestra, no se usa. En clubes, por ejemplo, los tres niveles rinden casi igual y la
predicción final es la más simple que estima goles, Elo + Dixon-Coles ([ADR-013](docs/F2_adr/ADR-013-modelo-de-clubes.md)).

![Final del Clausura 2026](docs/img/final-clausura.png)

### Pronósticos que no se pueden retocar

Antes de cada fecha de la liga argentina, una corrida de GitHub Actions entrena el modelo con los últimos resultados y
publica las probabilidades en la rama `registro`. Cada archivo lleva la huella del anterior y un comando comprueba que
ninguno haya cambiado. Después puntúa cada partido contra dos referencias simples, y
[la web](https://web-production-3faf86b5.up.railway.app/pronosticos) muestra aciertos y errores
([ADR-015](docs/F2_adr/ADR-015-registro-inmutable-y-automatizacion.md)). El estreno es la fecha 1 del Apertura 2027.

## Ingeniería

- **Arquitectura limpia.** El dominio no hace I/O ni conoce frameworks; la CLI y la web son
  los únicos puntos donde se arma todo. Un test de arquitectura lo verifica.

  ```
  src/horizonte_de_gol/
    domain/          modelos, simulador y backtesting: sin I/O ni frameworks
    infrastructure/  lectura y escritura de CSV, JSON y YAML
    aplicacion/      casos de uso compartidos por la CLI y la web
    cli/             línea de comandos (Typer)
    web/             FastAPI + Jinja2, HTML del servidor
  ```

- **Calidad.** ~600 tests (unitarios, de propiedades con Hypothesis, de integración y e2e),
  98 % de cobertura, `ruff` y `mypy --strict` limpios. CI en cada PR, incluida la imagen
  Docker.
- **Sin fugas de datos.** Todo backtest separa entrenamiento y test por fecha; la web no
  arranca si el modelo "retro" vio datos del período que evalúa.
- **Errores explícitos.** Nada falla en silencio: si falta un artefacto o un dato no cierra,
  el sistema dice qué y se detiene.
- **Web segura por defecto.** Sin JavaScript ni base de datos, CSP estricta, solo `GET`,
  límite de pedidos por IP, contenedor sin root. Ver [SECURITY.md](SECURITY.md).
- **Decisiones documentadas.** Requisitos en EARS ([SRS](docs/F1_srs.md)), 15 ADRs con su
  señal de cambio ([docs/F2_adr/](docs/F2_adr/)) y una
  [constitución](docs/constitucion.md) con los principios que no se negocian.

**Stack:** Python 3.11+ · NumPy · SciPy · pandas · Pydantic v2 · Typer · FastAPI · Jinja2 ·
pytest · Hypothesis · ruff · mypy · uv · Docker · GitHub Actions · Railway.

## Probarlo

Requiere Python 3.11+ y [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run horizonte-de-gol --help

# Entrenar sin ver partidos desde una fecha
uv run horizonte-de-gol elo calcular --fecha-corte 2026-06-11
uv run horizonte-de-gol elo calibrar --fecha-corte 2026-06-11
uv run horizonte-de-gol dixon-coles estimar --fecha-corte 2026-06-11
uv run horizonte-de-gol capa2 calibrar --fecha-corte 2026-06-11

# Predecir, simular y evaluar
uv run horizonte-de-gol predecir completo --local Argentina --visitante Brazil --nivel 2
uv run horizonte-de-gol simular torneo data/torneos/mundial_2026.yaml --n 100000
uv run horizonte-de-gol backtest partidos --desde 2026-06-11
```

### Web local

```bash
scripts/generar_artefactos.sh data/artifacts/actual "$(uv run python scripts/corte_actual.py)"
scripts/generar_artefactos.sh data/artifacts/retro 2026-06-11
scripts/generar_artefactos.sh data/artifacts/clubes \
  "$(uv run python scripts/corte_actual.py data/raw/clubes/argentina.csv)" \
  data/raw/clubes/argentina.csv config/clubes.yaml
scripts/generar_artefactos.sh data/artifacts/clubes_retro 2026-01-01 \
  data/raw/clubes/argentina.csv config/clubes.yaml
uv run uvicorn --factory horizonte_de_gol.web.app:app_desde_entorno --port 8000
```

O con Docker, que genera los artefactos en el build:

```bash
docker build -t horizonte-de-gol-web .
docker run -p 8000:8000 horizonte-de-gol-web
```

La configuración va por variables de entorno con prefijo `HDG_` (ver
[configuracion.py](src/horizonte_de_gol/web/configuracion.py)). En producción, fijá
`HDG_HOSTS` con el dominio real. La imagen trae `HDG_PROXY_DE_CONFIANZA=1`, correcto solo
si el proxy de adelante pisa `X-Real-IP` (Railway lo hace).

### Tests

```bash
uv run pytest -q
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests
uv run pip-audit --skip-editable
```

## Datos

- Selecciones: [martj42/international_results](https://github.com/martj42/international_results) (CC0).
- Liga argentina: [futbol-argentino-data](https://github.com/rhinoah/futbol-argentino-data), armado desde Wikipedia (CC BY-SA 4.0).

Los datasets están versionados en `data/raw/` con su checksum ([detalle](data/README.md)).

## Licencia

El código está bajo licencia [MIT](LICENSE). Los datos y los recursos de terceros conservan las
suyas: resultados de selecciones CC0, banderas de flag-icons (MIT), tipografías SIL OFL 1.1
(ver `src/horizonte_de_gol/web/estaticos/`). El dataset de la liga argentina
(`data/raw/clubes/argentina.csv`) deriva de futbol-argentino-data y se comparte con su misma
licencia, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es).

## Autor

**Giuliano Zulatto** · estudiante de Ingeniería en Software en Córdoba, Argentina, y
desarrollador backend. [LinkedIn](https://www.linkedin.com/in/giulianozulatto/) · [GitHub](https://github.com/giuliano-z)

Desarrollado con asistencia de IA (Claude Code) siguiendo mi propia metodología, GZSM:
specs con requisitos EARS, ADRs, TDD y una revisión independiente por cada cambio.

Proyecto personal de datos. **No es consejo de apuestas.**
