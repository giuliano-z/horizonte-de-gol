# ADR-002: Patrón de extensión para capas y factores — Protocol + Registry + Decorator

**Estado:** Propuesto
**Fecha:** 2026-06-15
**Proyecto:** Horizonte de Gol
**Fase:** F2 — Diseño de Arquitectura (GZSM v1.1)
**Depende de:** ADR-001 (sin framework de aplicación)

---

## Contexto

- RNF-005 (el más restrictivo del SRS): cada capa (0-3) y cada factor de
  Capa 2 debe poder habilitarse/deshabilitarse vía configuración, **sin
  modificar código de las demás**.
- RF-014 (backtesting) ejecuta el pipeline con configuraciones acumulativas:
  "Capa 0" / "Capa 0+1" / "Capa 0+1+2" / "Capa 0+1+2+3".
- RF-009 combina la probabilidad base de **Dixon-Coles (RF-004)** con los
  deltas logit de los factores activos de Capa 2, vía suma de logits +
  softmax + desglose.
- RF-003 usa el rating Elo (Capa 0, RF-001) como **prior** para estimar
  α/β de equipos con pocos partidos — es una dependencia en la fase de
  *estimación* (fit), no en la de *predicción* (predict).
- ADR-001: el dominio no depende de ningún framework externo (ni Pydantic,
  ni Django, ni nada que no sea stdlib/numpy/scipy/pandas).

**El insight clave:** Capa 0 y Capa 1 **no son una cadena que se decora
entre sí** — son dos formas alternativas de generar P_base (Elo vs
Dixon-Coles), seleccionadas según el `nivel_maximo_capa` configurado. Capa 2
sí decora: toma el P_base que produjo Capa 0 o Capa 1 y lo ajusta con
deltas. Esto separa el problema en dos patrones distintos, cada uno resuelto
con la herramienta que le corresponde — no fuerzo todo a un solo patrón.

## Decisión

### 1. Dos mecanismos de toggle, no uno

RNF-005 describe dos cosas distintas que requieren mecanismos distintos:

| Mecanismo | Qué controla | Naturaleza | Dónde vive en config |
|---|---|---|---|
| `nivel_maximo_capa` (0-3) | Hasta qué capa corre el pipeline | **Acumulativo/secuencial** — Capa 2 necesita el P_base de Capa 0/1; Capa 3 necesita el P_final de Capa 2 (o el de la capa más alta activa). | Un entero en `ConfiguracionPipeline`. |
| `factores_capa2_activos` | Qué factores de Capa 2 (forma, h2h, descanso, plantel) suman su delta en RF-009 | **Independientes entre sí** — son deltas que se suman, no alternativas excluyentes. | Un `frozenset[str]` con los nombres activos. |

Mezclar ambos en una sola lista de "capas activas" generaría ambigüedad
(¿"Capa 2 sin forma" es una capa deshabilitada o un factor deshabilitado?).
Separarlos es lo que hace que RF-014 y RNF-005 sean expresables sin casos
especiales.

### 2. `CapaPredictiva` — interfaz común para Capa 0, Capa 1 y el integrador de Capa 2

```python
# domain/interfaces/capa_predictiva.py
class CapaPredictiva(Protocol):
    def predecir(self, partido: Partido, contexto: ContextoPrediccion) -> PrediccionWDL:
        ...
```

- `Capa0Predictor` (RF-002) y `Capa1Predictor` (RF-004) **implementan ambos**
  este Protocol de forma independiente — son Strategies intercambiables
  para generar P_base.
- `IntegradorCapa2` (RF-009) **también implementa `CapaPredictiva`**, pero
  es un **Decorator**: en su constructor recibe el `CapaPredictiva` que
  produce P_base (Capa1Predictor si `nivel_maximo_capa >= 1`, sino
  Capa0Predictor) y la lista de `FactorCapa2` activos.

Esto significa que **Capa 3 y la CLI llaman siempre a
`predictor_final.predecir(partido, contexto)`**, sin importar si el
resultado viene de Capa 0 sola, Capa 1 sola, o Capa 1 + Capa 2 con 3
factores activos. El `PipelineBuilder` es el único lugar que sabe cómo se
armó `predictor_final`.

### 3. Capa 2: Strategy + Registry para los factores

```python
# domain/interfaces/factor_capa2.py
class FactorCapa2(Protocol):
    nombre: str
    def calcular_delta(self, partido: Partido, contexto: ContextoPrediccion) -> DeltaLogit:
        ...

# domain/layers/capa2_factores/registry.py
_REGISTRY: dict[str, FactorCapa2] = {}

def registrar_factor(factor: FactorCapa2) -> FactorCapa2:
    _REGISTRY[factor.nombre] = factor
    return factor

def factores_disponibles() -> dict[str, FactorCapa2]:
    return dict(_REGISTRY)
```

```python
# domain/layers/capa2_factores/forma.py
@registrar_factor
class FactorForma:
    nombre = "forma"
    def calcular_delta(self, partido, contexto) -> DeltaLogit:
        ...  # RF-005
```

```python
# domain/layers/capa2_factores/__init__.py
# Registro explícito — agregar un factor nuevo = agregar una línea acá.
from . import forma, h2h, descanso, plantel  # noqa: F401
```

`PipelineBuilder` construye `IntegradorCapa2` filtrando
`factores_disponibles()` contra `factores_capa2_activos` de la config. Agregar
o quitar un factor de la *ejecución* = cambiar el YAML. Agregar un factor
*nuevo* al sistema = un archivo + una línea de import (no se toca builder,
integrador, ni otros factores) — esto es lo que pide RNF-005 y OCP.

RF-008 (plantel/Transfermarkt) se registra igual que los demás, pero si la
infraestructura de datos no está configurada, `calcular_delta` devuelve
`DeltaLogit(0, 0, aplicado=False)` — RF-008 ya contempla este caso
explícitamente.

### 4. Fit vs. Predict — separar estimación de predicción

RF-001/003 (estimar Elo y α/β) son un **paso offline** que corre sobre el
histórico y persiste artefactos (tabla equipo→rating, equipo→(α,β), ρ, γ, d
calibrado). RF-002/004 (predecir) **leen** esos artefactos persistidos. Esto
se refleja en la estructura: cada capa tiene `estimador.py` (fit) y
`predictor.py` (predict). La dependencia de RF-003 hacia el Elo de RF-001
(prior para equipos con <5 partidos) ocurre **dentro de
`capa1_dixon_coles/estimador.py`**, que recibe la tabla de ratings ya
calculada — es una dependencia de datos en tiempo de fit, no una dependencia
de Protocol en tiempo de predict.

### 5. Estructura de directorios resultante

```
src/
  horizonte_de_gol/
    domain/
      entities/
        equipo.py
        partido.py
        prediccion.py            # PrediccionWDL, MatrizGoles
        delta_logit.py
        contexto.py              # ContextoPrediccion
        configuracion.py         # ConfiguracionPipeline (dataclass plano)
        resultado_simulacion.py
      interfaces/
        capa_predictiva.py       # Protocol — Capa0, Capa1, IntegradorCapa2
        factor_capa2.py          # Protocol — factores de Capa 2
        estimador.py             # Protocol — paso fit de cada capa
        simulador_torneo.py      # Protocol — Capa 3
      layers/
        capa0_elo/
          estimador.py            # RF-001 (fit)
          predictor.py            # RF-002 (predict) — implementa CapaPredictiva
        capa1_dixon_coles/
          estimador.py            # RF-003 (fit, usa ratings de Capa0 como prior)
          predictor.py            # RF-004 (predict) — implementa CapaPredictiva
        capa2_factores/
          forma.py                 # RF-005
          h2h.py                   # RF-006
          descanso.py              # RF-007
          plantel.py               # RF-008
          integrador.py            # RF-009 — Decorator, implementa CapaPredictiva
          registry.py
          __init__.py              # imports explícitos → puebla el registry
        capa3_montecarlo/
          grupos.py                 # RF-010
          bracket.py                # RF-011
          resumen.py                # RF-012
      pipeline/
        builder.py                  # PipelineBuilder (composition root)
      backtesting/
        evaluador.py                 # RF-014
        metricas.py                   # accuracy, Brier, log-loss
    infrastructure/
      data_loaders/
        historico.py                  # carga + validación dataset (RNF-009)
        fixture.py                     # carga definición torneo (JSON/YAML)
      persistence/
        ratings_store.py               # JSON — artefactos Capa 0
        dixon_coles_store.py           # JSON — artefactos Capa 1
      config/
        schema.py                       # modelos Pydantic (validación YAML)
        loader.py                        # YAML → ConfiguracionPipeline (domain)
    cli/
      main.py                            # Typer app
      comandos/
        elo.py        predecir.py
        pipeline.py   backtest.py   simular.py
tests/
  unit/
    domain/...                            # espeja domain/ 1:1
  integration/
    pipeline/                              # PipelineBuilder con distintas configs
    infrastructure/                         # data_loaders, persistence
  e2e/
    cli/                                    # typer.testing.CliRunner — happy path RF-013
```

### 6. Convención de nombres

Identificadores de código (módulos, clases, funciones) en **inglés**, salvo
los que mapean 1:1 a términos del SRS que ya están en español y son parte del
lenguaje ubicuo del dominio (`Equipo`, `Partido`, `DeltaLogit`,
`PrediccionWDL`, `capa0_elo`, etc. — estos quedan en español porque así
están en el SRS y así los vas a buscar dentro de 6 meses). Docstrings,
mensajes de error y todo el output de la CLI (`--help`, RNF-007) en español
rioplatense. Esto evita la mezcla "media clase en inglés, media en español"
que termina siendo más costosa de mantener que elegir un criterio y
aplicarlo consistentemente.

### 7. Sobre Playwright (F3.2)

F3.2 menciona Playwright para E2E — no aplica acá, no hay UI web. El
equivalente E2E para RF-013/014 es `typer.testing.CliRunner`: invoca el
comando real, captura stdout, valida el happy path completo. Lo documento
para que no se interprete como un gap de la estrategia de testing.

## Alternativas evaluadas

- **Forzar Capa 0→1→2→3 como una única cadena de decorators**: descartado.
  Capa 1 no refina la salida de Capa 0 (son modelos independientes); forzarlo
  habría generado una interfaz artificial. El Decorator real (Capa 2 sobre
  P_base) es el único caso genuino de "envolver y ajustar una predicción".

- **Descubrimiento dinámico de factores** (escanear `capa2_factores/` con
  `importlib` buscando clases que cumplan `FactorCapa2`): descartado. Con 4
  factores, el costo de un import explícito es nulo y la ganancia en
  debuggability ("¿qué factores están registrados? mirá el `__init__.py`")
  es alta.

- **`ConfiguracionPipeline` como modelo Pydantic** (que el dominio importe
  directamente): descartado — violaría ADR-001. Pydantic vive en
  `infrastructure/config/`, que mapea a un `dataclass` plano del dominio.

- **ABC con herencia en lugar de `Protocol`**: descartado. `Protocol` da
  structural typing — un factor no necesita heredar de nada para cumplir el
  contrato, lo que reduce el acoplamiento entre `capa2_factores/` y
  `interfaces/` a "mismo shape", no "misma jerarquía".

## Consecuencias positivas

- RNF-005 queda resuelto estructuralmente y de forma testeable: un test de
  integración puede instanciar `PipelineBuilder` con las 4 combinaciones de
  RF-014 y verificar que `predictor_final` es del tipo esperado en cada caso.
- Cada capa es testeable en aislamiento contra el `Protocol`, sin levantar
  las demás — ayuda directamente a RNF-004 (≥80% cobertura dominio).
- Capa 3 queda aislada del resto, lo que permite optimizarla (vectorización
  numpy para RNF-001/002) sin tocar Capas 0-2.
- El fit/predict split deja un camino claro para que `backtesting/evaluador.py`
  (RF-014) reutilice exactamente el mismo `PipelineBuilder` que usa
  producción, solo cambiando `nivel_maximo_capa`.

## Consecuencias negativas / deuda aceptada

- Dos mecanismos de configuración (`nivel_maximo_capa` +
  `factores_capa2_activos`) exigen que el YAML y su validación (Pydantic,
  RNF-009) sean muy claros — si no, es la fuente más probable de confusión
  para alguien nuevo en el proyecto. Mitigado con comentarios en el template
  de config y mensajes de error explícitos.
- La semántica exacta de "0+1+2+3" en RF-014 (¿corre Monte Carlo por partido
  del test set, o solo evalúa P_final?) queda abierta — se resuelve al
  implementar `backtesting/evaluador.py` en F3, sin bloquear esta decisión
  estructural (Axioma 3: diferir). **Resuelto en
  [ADR-010](ADR-010-backtesting-partidos-y-torneo.md):** 0+1+2+3 se evalúa a nivel torneo.
- Registro explícito vía `__init__.py` agrega un paso manual (1 línea) al
  crear un factor nuevo — aceptado a cambio de explicitud.

## RNF impactados

| RNF | Impacto |
|---|---|
| RNF-005 | Satisfecho — ver Decisión §1-3. |
| RNF-004 | Facilitado — cada capa testeable contra su Protocol en aislamiento. |
| RNF-003 (reproducibilidad) | Facilitado — sin estado compartido oculto entre capas; cada `CapaPredictiva` es independiente y stateless a nivel de predicción. |
| RNF-001/002 (rendimiento) | Facilitado — Capa 3 aislada permite optimizar sin efectos colaterales en Capas 0-2. |
