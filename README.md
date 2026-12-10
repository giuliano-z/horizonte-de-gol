# Horizonte de Gol

Motor de predicción de partidos de selecciones, con CLI y una web pública de solo lectura.
Combina cuatro capas que se validan por separado contra partidos que el modelo no vio:

1. **Elo** con propensión al empate calibrada (modelo de Davidson).
2. **Dixon-Coles**: ataque y defensa por selección con decaimiento temporal; el Elo hace de
   prior para las selecciones con pocos partidos.
3. **Factores**: forma reciente, enfrentamientos previos y descanso, como ajustes en espacio
   logit con coeficientes calibrados fuera de muestra y desglose por factor.
4. **Monte Carlo** de torneos completos (grupos, mejores terceros, llave, alargue y penales),
   vectorizado: 100.000 Mundiales de 48 equipos en ~1,5 s.

Proyecto personal de portfolio. **No es consejo de apuestas.**

## Resultados (fuera de muestra)

Modelo congelado el 2026-06-11 (día del partido inaugural del Mundial 2026) y evaluado en
los partidos que se jugaron después:

| Conjunto | Partidos | Al azar | Elo | + Dixon-Coles | + factores |
|---|---|---|---|---|---|
| Todos los partidos (log-loss) | 649 | 1,099 | 0,871 | 0,861 | **0,856** |
| Mundial 2026 (log-loss) | 104 | 1,099 | 0,851 | 0,851 | **0,818** |
| Mundial 2026 (aciertos) | 104 | 33 % | 65,4 % | 65,4 % | **66,3 %** |

Retro del Mundial 2026: España, el campeón, era la 2ª favorita del modelo (10,1 %) y
España–Argentina, la final real, era la final más probable.

## Uso

Requiere Python 3.11+ y [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run horizonte-de-gol --help

# Entrenar con corte en una fecha (sin ver partidos de ese día en adelante)
uv run horizonte-de-gol elo calcular --fecha-corte 2026-06-11
uv run horizonte-de-gol elo calibrar --fecha-corte 2026-06-11
uv run horizonte-de-gol dixon-coles estimar --fecha-corte 2026-06-11
uv run horizonte-de-gol capa2 calibrar --fecha-corte 2026-06-11

# Predecir, simular y evaluar
uv run horizonte-de-gol predecir completo --local Argentina --visitante Brazil --nivel 2
uv run horizonte-de-gol simular torneo data/torneos/mundial_2026.yaml --n 100000
uv run horizonte-de-gol backtest partidos --desde 2026-06-11
uv run horizonte-de-gol backtest torneo data/torneos/mundial_2026.yaml
```

### Web

La web carga dos modelos: el *actual* (todos los datos) y el *retro* (corte 2026-06-11).

```bash
scripts/generar_artefactos.sh data/artifacts/actual "$(uv run python scripts/corte_actual.py)"
scripts/generar_artefactos.sh data/artifacts/retro 2026-06-11
uv run uvicorn --factory horizonte_de_gol.web.app:app_desde_entorno --port 8000
```

O con Docker, que genera los artefactos en el build:

```bash
docker build -t horizonte-de-gol-web .
docker run -p 8000:8000 horizonte-de-gol-web
```

Variables de entorno (prefijo `HDG_`): `ARTEFACTOS_ACTUAL`, `ARTEFACTOS_RETRO`,
`N_SIMULACIONES`, `SEED`, `HOSTS` (lista separada por comas), `PROXY_DE_CONFIANZA` (0/1),
`LIMITE_POR_MINUTO` y `URL_REPO`. Ver [configuracion.py](src/horizonte_de_gol/web/configuracion.py).

En producción conviene fijar `HDG_HOSTS` con el dominio real (por defecto acepta cualquier
Host). La imagen trae `HDG_PROXY_DE_CONFIANZA=1`: toma la IP del último salto de
`X-Forwarded-For`, lo que es correcto con exactamente un proxy delante (Railway). Sin proxy,
o con dos encadenados, hay que ajustarlo.

## Arquitectura

```
src/horizonte_de_gol/
  domain/          modelos, simulador y backtesting: sin I/O ni frameworks
  infrastructure/  lectura y escritura de CSV, JSON y YAML
  aplicacion/      casos de uso compartidos por la CLI y la web
  cli/             composition root de la línea de comandos (Typer)
  web/             composition root de la web (FastAPI + Jinja2, HTML del servidor)
```

Las dependencias apuntan al dominio y un test de arquitectura lo verifica. La web no tiene
base de datos ni cuentas: todo lo caro se precalcula al arrancar y las páginas funcionan sin
JavaScript, con CSP estricta y límite de tasa por IP.

## Documentación

- Estado y próximo paso: [docs/estado.md](docs/estado.md)
- Requisitos: [docs/F1_srs.md](docs/F1_srs.md) · Decisiones: [docs/F2_adr/](docs/F2_adr/)
- Principios: [docs/constitucion.md](docs/constitucion.md) · Glosario: [docs/glosario.md](docs/glosario.md)

## Tests y calidad

```bash
uv run pytest -q
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests
uv run pip-audit --skip-editable
```

## Datos

Resultados históricos de [martj42/international_results](https://github.com/martj42/international_results)
(CC0), versionados en `data/raw/` con su checksum.
