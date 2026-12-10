# ADR-006 — El dominio no hace I/O: los artefactos entran por el composition root

*Fecha: 2026-12-10 · Estado: aceptado · Decide: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [ADR-001](ADR-001-sin-framework-aplicacion.md) · [ADR-002](ADR-002-patron-capas-factores-pipeline.md) · [spec RF-002](../specs/RF-002-prediccion-elo.md) · [constitución](../constitucion.md)*

## Contexto
Al revisar RF-002 aparecieron tres síntomas del mismo problema:
1. `EstimadorElo` (dominio) importaba `infrastructure.persistence` y escribía el JSON.
2. `calibrador.py` (dominio) leía el CSV con `pd.read_csv`, leía y reescribía el JSON y
   repetía las constantes de Elo (K, ventaja, rating inicial) en vez de usar la config.
3. `PipelineBuilder` construía `Capa0Predictor()` sin datos. Para que eso compilara, el
   predictor terminó con `ratings=None, d=0.3` por default: una predicción "válida" con
   ratings vacíos y una `d` inventada. Es la degradación silenciosa que la constitución prohíbe.

El origen es que ADR-002 dice que los predictores "leen los artefactos persistidos", pero no
dice **quién** los lee ni cómo llegan al dominio.

## Decisión
El dominio recibe datos y devuelve datos; nunca toca archivos. Los artefactos entrenados
entran al dominio como dataclasses inmutables (`ParametrosCapa0`, y luego `ParametrosCapa1`,
`ParametrosCapa2`) agrupadas en `ArtefactosModelo`, que la capa de infraestructura carga y
valida, y que el composition root (CLI o web) le pasa a `PipelineBuilder`.

- **Fit:** `EstimadorElo.estimar(historico) -> dict[Equipo, float]`, y
  `calibrar_d(historico, config, fecha_corte) -> ResultadoCalibracionD`. El Protocol
  `Estimador` pasa a ser genérico en lo que devuelve.
- **Persistencia:** `infrastructure/persistence/*_store.py` escribe y lee los JSON, de forma
  atómica, y traduce "falta un artefacto o un parámetro sin calibrar" a
  `ArtefactoNoDisponibleError`, con el comando que hay que correr.
- **Predict:** cada predictor exige sus parámetros en el constructor, sin defaults.
  `PipelineBuilder(config, artefactos)` falla con un error explícito si el nivel pedido
  necesita un artefacto que no está. Con RF-002 solo existe el artefacto de la Capa 0;
  el builder sigue armando el stub de la Capa 1 hasta que RF-004 agregue
  `ParametrosCapa1` a `ArtefactosModelo` y el chequeo correspondiente.
- Un test de arquitectura recorre `domain/` y falla si encuentra imports de
  `infrastructure`, `cli`, Pydantic, YAML, Typer o FastAPI, o llamadas de I/O
  (`open`, `print`, `read_csv`, `read_text`, `write_text`, `to_csv`, `load`/`save` y
  similares). Los imports relativos se resuelven antes de chequear, y también quedan
  prohibidos `sys`, `os`, `io`, `pickle`, `shutil` y `subprocess`.

## Alternativas consideradas
- **Que cada predictor cargue su JSON (repositorio inyectado):** agrega un puerto por capa
  sin ganancia, porque los artefactos son chicos y se cargan una vez por corrida.
- **Mantener los defaults y documentarlos:** es exactamente la degradación silenciosa que se
  quiere evitar; una `d` inventada produce probabilidades plausibles y falsas.

## Consecuencias
- El dominio se testea sin `tmp_path` ni archivos; los tests de RF-001 cambian el arnés
  (leen lo que devuelve `estimar` en vez de releer el JSON) pero mantienen todas sus aserciones.
- La CLI y la web van a compartir un único punto de armado (`cargar_artefactos` +
  `PipelineBuilder`), que llega con RF-013 (pipeline completo por CLI). Hasta entonces cada
  comando carga el artefacto que necesita con el store de infraestructura.
- Hay un paso más en la CLI: cargar artefactos antes de construir el pipeline.

## Señal de cambio
Si los artefactos crecen tanto que cargarlos enteros deja de ser razonable (por ejemplo, ratings
de clubes de todo el mundo con historial diario), pasar a un puerto de lectura perezosa.
