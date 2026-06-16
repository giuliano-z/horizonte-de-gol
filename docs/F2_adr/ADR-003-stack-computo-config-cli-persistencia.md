# ADR-003: Stack de cómputo, configuración, CLI, persistencia y testing

**Estado:** Aceptado (F2 cerrado 2026-06-15; stack ya implementado en el scaffold de F3)
**Fecha:** 2026-06-15
**Proyecto:** Horizonte de Gol
**Fase:** F2 — Diseño de Arquitectura (GZSM v1.1)
**Depende de:** ADR-001 (sin framework de aplicación), ADR-002 (Protocol + Registry + Decorator)

---

## Contexto

ADR-001 fija "librería Python + CLI, sin framework de aplicación". ADR-002
define el patrón de capas y deja explícitas varias necesidades concretas que
todavía no tienen tecnología asignada:

- Cómputo vectorizado para Elo, MLE de Dixon-Coles y Monte Carlo (RNF-001/002).
- RNG determinista, sin estado global, instanciable por simulación (RNF-003).
- `ConfiguracionPipeline` como dataclass plano en `domain/`, pero algo en
  `infrastructure/config/` tiene que parsear y validar el YAML (RNF-005,
  RNF-009).
- Validación de esquema de datasets históricos y test sets (RNF-009).
- Persistencia de artefactos de Capa 0/1 sin DB (RNF-006, ADR-001).
- CLI auto-documentada (RNF-007).
- Suite de tests ≥80% en dominio, con muchísimos criterios de aceptación que
  son invariantes numéricos ("la suma da 1.0 ± tolerancia") — RNF-004.
- Auditoría de dependencias (RNF-008).

## Decisión

### 1. Cómputo numérico — numpy + scipy

- **numpy** para Elo (RF-001/002), matrices de probabilidad Dixon-Coles
  (RF-004) y vectorización de Monte Carlo (RF-010/011).
- **scipy.optimize** (`minimize`, método L-BFGS-B) para la estimación MLE de
  α/β/ρ/γ en Dixon-Coles (RF-003) y la calibración de `d` (RF-002). Es el
  estándar de facto para este tipo de optimización, ampliamente validado —
  exactitud sin reinventar un optimizador propio.

### 2. Datos tabulares — pandas

`pandas` para cargar y manipular los datasets históricos (CSV de
Kaggle/OpenFootball/EloRatings.net, §6 SRS). Evalué `polars` (más rápido,
menor uso de memoria) pero con datasets de miles de filas el margen de
RNF-001/002 (≤5min para 100k sims, ≤10min pipeline completo) es irrelevante
para esta capa — el costo está en Monte Carlo, no en cargar CSVs. `pandas`
tiene mejor interop con scipy/numpy y menor curva de aprendizaje → bajo
mantenimiento. Si algún dataset crece a un punto donde esto importe, es un
cambio acotado a `infrastructure/data_loaders/` (DIP ya lo aísla) — decisión
diferida, Axioma 3.

### 3. RNG determinista — `numpy.random.Generator` (PCG64)

Cada corrida de Monte Carlo (RF-010/011) recibe su propio
`np.random.Generator(np.random.PCG64(seed))`, pasado explícitamente como
parámetro — **nunca** `np.random.seed()` global. PCG64 es el bit generator
recomendado por numpy desde la introducción de la API `Generator` (2019),
con mejores propiedades estadísticas que el legacy `RandomState` y sin
estado compartido oculto entre módulos.

Esto satisface RNF-003 directamente: mismo seed + misma config → mismo
Generator → misma secuencia de números → mismos resultados (±1e-9 para los
pasos de MLE, donde la tolerancia cubre diferencias mínimas de
implementación de BLAS entre plataformas — no del RNG).

### 4. Configuración — Pydantic v2 + PyYAML, en `infrastructure/config/`

- `infrastructure/config/schema.py`: modelos Pydantic que validan la
  estructura del YAML (tipos, rangos, presencia de claves). Pydantic v2 da
  mensajes de error claros y específicos — clave para el criterio de RNF-009
  ("el sistema rechaza la ejecución con un mensaje de error específico").
- `infrastructure/config/loader.py`: `yaml.safe_load(...)` (nunca
  `yaml.load` sin loader — ejecutar YAML arbitrario sería un riesgo de
  seguridad innecesario, Axioma 5) → valida con Pydantic → **mapea a
  `ConfiguracionPipeline`** (dataclass plano de `domain/entities/`).
- El dominio nunca importa Pydantic (ADR-001). Pydantic vive enteramente en
  `infrastructure/`.

**Boceto de la config** (todos los parámetros de RNF-005 quedan acá, cero
hardcodeo):

```yaml
pipeline:
  nivel_maximo_capa: 2          # 0-3, acumulativo (ADR-002 §1)
  seed: 42
  n_simulaciones: 100000

capa0_elo:
  rating_inicial: 1500
  k: 32
  ventaja_local: 100

capa1_dixon_coles:
  xi: 0.0019                     # time-decay
  min_partidos_para_estimacion: 5

capa2_factores:
  activos: [forma, h2h, descanso]   # plantel omitido -> delta=0 (RF-008)
  forma:
    n_partidos: 5
  h2h:
    m_enfrentamientos: 10
    umbral_minimo: 3
  descanso:
    techo_dias: 7
```

### 5. CLI — Typer

`typer` (construido sobre Click) para RF-013/014 y comandos auxiliares
(`elo`, `predecir`, `simular`). Genera `--help` con descripción, parámetros
y defaults a partir de type hints — cumple RNF-007 ("100% de los comandos
soportan --help... con al menos un ejemplo de uso") con mínimo boilerplate
manual (solo agregamos el ejemplo en el docstring de cada comando).

### 6. Persistencia de artefactos — JSON plano, sin DB

Artefactos de Capa 0 (`ratings.json`: equipo→rating, `d` calibrado) y Capa 1
(`dixon_coles.json`: equipo→(α,β), ρ, γ global) se persisten como **JSON**
en un directorio de datos del proyecto (ej. `data/artifacts/`).

- Reafirma ADR-001: sin DB, RNF-006 (instalación mínima) se mantiene trivial.
- JSON (no `pickle`): determinístico, legible/diffeable en git, sin riesgo
  de deserialización insegura.
- Tamaño irrelevante (decenas de equipos) — no hay argumento de performance
  para otro formato.

### 7. Testing — pytest + pytest-cov + Hypothesis

- `pytest` + `pytest-cov` para cobertura ≥80% en dominio (RNF-004).
- `hypothesis` para los invariantes numéricos que dominan los criterios de
  aceptación del SRS: "P(W)+P(D)+P(L)=1.0 (±0.001)", "la matriz suma 1.0",
  "ΣP(campeón)=1.0 (±0.01)", "mismo seed → resultados idénticos". Hypothesis
  genera muchos casos (ratings extremos, equipos sin historial, etc.) y
  verifica la propiedad, en vez de depender solo de ejemplos fijos — mucho
  más efectivo para "exactitud" que tests puntuales.
- E2E (RF-013/014 happy path): `typer.testing.CliRunner` — no Playwright
  (ADR-002 §7, no hay UI web).

### 8. Calidad estática y seguridad — ruff + mypy + pip-audit

- `ruff` para lint *y* formato (`ruff format`) — un solo binario, reemplaza
  flake8 + black + isort. Ya está en F3.3 del pipeline CI/CD.
- `mypy` para chequear que cada `Capa0Predictor`/`Capa1Predictor`/
  `IntegradorCapa2`/`FactorCapa2` cumple los `Protocol` definidos en
  ADR-002 — sin esto, un Protocol incumplido solo se detecta en runtime.
- `pip-audit` (dev-only) para RNF-008, corrido en CI antes de cada release.

### 9. Empaquetado y gestión de dependencias — `pyproject.toml` + `uv`

- `pyproject.toml` (PEP 621), layout `src/` (ADR-002 §5).
  `requires-python = ">=3.11"` (RNF-006 lo pide así); desarrollo en Python
  3.13 (tu entorno actual) sin romper el piso declarado.
- **`uv`** como gestor de entorno/dependencias: `uv sync` resuelve e instala
  todo (incluye lockfile `uv.lock` para reproducibilidad de dependencias,
  complementario a RNF-003 a nivel de entorno). RNF-006 pide "≤3 comandos
  sin configuración manual" — con `uv` es literalmente `git clone` + `uv
  sync` + ejecutar el CLI. `pip install -e .` queda como alternativa
  documentada en el README para quien no use `uv`, sin que el proyecto
  dependa de él.
- Grupo `dev` en `pyproject.toml`: pytest, pytest-cov, hypothesis, ruff,
  mypy, pip-audit.

## Alternativas evaluadas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| pandas | polars | Margen de RNF-001/002 no está en la carga de datos; pandas tiene mejor interop con scipy y menor curva de aprendizaje. Diferido si hace falta (Axioma 3). |
| Pydantic v2 | `dataclasses` + validación manual / `marshmallow` | Pydantic da mensajes de error específicos por campo (RNF-009) sin código repetitivo, y v2 (core en Rust) no agrega costo de performance relevante. |
| JSON | SQLite | Reafirma ADR-001 — no hay necesidad real de un motor de DB para tablas equipo→valor de decenas de filas. |
| `numpy.random.Generator` | `random` stdlib / `np.random.seed()` global | Generator es instanciable (sin estado global = sin acoplamiento oculto entre tests/módulos) y es el estándar recomendado por numpy para reproducibilidad desde 2019. |
| Typer | Click puro / argparse | Typer = Click + menos boilerplate para RNF-007. argparse (stdlib, cero deps) se descartó porque generar `--help` con ejemplos a mano para cada comando de RF-013/014 es trabajo repetitivo que Typer evita. |
| `uv` | `pip` + `venv` puro | `uv` es más rápido, da lockfile (reproducibilidad de entorno) y cumple "≤3 comandos" de RNF-006 con margen. `pip` queda documentado como fallback — cero lock-in. |
| `ruff` (lint+format) | flake8 + black + isort | Un binario, mismo resultado, menos configuración que mantener — bajo mantenimiento. |

## Consecuencias positivas

- Cada pieza del stack está justificada contra un RNF concreto — nada entró
  "porque sí" o por hábito del stack de Django.
- El dominio sigue con cero dependencias externas más allá de
  numpy/scipy (ADR-001 se mantiene intacto).
- La combinación Pydantic (infra) + dataclass plano (domain) + Protocol
  (ADR-002) da una cadena de validación → tipado que detecta errores lo más
  temprano posible: Pydantic en el borde (YAML/datasets), mypy en
  desarrollo, Hypothesis en tests.
- `uv` + `pyproject.toml` + JSON sin DB hace que clonar el repo y correr el
  pipeline completo sea, literalmente, dos comandos.

## Consecuencias negativas / deuda aceptada

- Pydantic v2 tiene un core compilado (Rust) — en general esto es una
  ventaja (performance, wheels precompiladas para plataformas comunes), pero
  es una dependencia binaria más a tener en cuenta si en el futuro se
  necesita un entorno muy restringido (ej. arquitecturas exóticas). Riesgo
  bajo y aceptado: es una de las librerías Python más usadas y con mejor
  soporte de wheels.
- `uv` es una herramienta relativamente nueva en el ecosistema (vs pip)
  — mitigado documentando `pip install -e .` como alternativa equivalente en
  el README, así RNF-006 no depende de una sola herramienta.
- Hypothesis agrega tiempo de ejecución a la suite de tests (genera muchos
  casos por test) — aceptable para tests de dominio que corren en CI, no
  para el loop de desarrollo más rápido (se puede correr con `-m "not
  hypothesis"` si hace falta iterar rápido — detalle de F3).

## RNF impactados

| RNF | Impacto |
|---|---|
| RNF-001/002 (rendimiento) | numpy/scipy vectorizado — margen amplio para 100k sims. |
| RNF-003 (reproducibilidad) | `Generator(PCG64(seed))` instanciado, sin estado global. |
| RNF-004 (cobertura ≥80%) | pytest-cov + Hypothesis, dominio sin deps de framework facilita aislamiento. |
| RNF-005 (modularidad/config) | Pydantic+YAML → `ConfiguracionPipeline`, todos los parámetros configurables sin tocar código. |
| RNF-006 (portabilidad) | `uv sync` (o `pip install -e .`) + JSON sin DB → instalación mínima. |
| RNF-007 (usabilidad CLI) | Typer → `--help` completo con mínimo esfuerzo. |
| RNF-008 (auditoría deps) | `pip-audit` en CI, superficie de dependencias acotada y justificada (esta tabla). |
| RNF-009 (validación datasets) | Pydantic en `infrastructure/data_loaders` y `config/`, mensajes de error específicos. |
