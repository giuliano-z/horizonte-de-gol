# Changelog

## RF-002 — cierre: dominio sin I/O y predictor sin defaults (2026-12-10)

### Cambiado
- `Capa0Predictor` exige `ParametrosCapa0` (ratings, d, ventaja local, rating inicial): se
  eliminaron los defaults `ratings=None, d=0.3` que permitían predicciones con datos inventados.
- La ventaja de local sale de la config (`capa0_elo.ventaja_local`); antes estaba fija en 100.
- `EstimadorElo.estimar()` devuelve los ratings y `calibrar_d()` devuelve un
  `ResultadoCalibracionD`; ninguno lee ni escribe archivos (ADR-006).
- La calibración usa la misma regla de actualización que el estimador (`recorrer_historico`) y
  la config, en vez de constantes duplicadas, y evalúa el log-loss vectorizado con numpy.
- `ratings_store` guarda `d_calibrado: null` hasta calibrar (antes, un placeholder 0.0) y la
  metadata de calibración; `cargar_parametros_capa0` falla con el comando a correr.
- CLI: `elo calcular` acepta `--fecha-corte` y `--config`; `predecir elo` usa `--sede local|neutral`
  y avisa por stderr si un equipo no tiene historial.

### Añadido
- Spec RF-002 (EARS), ADR-006 y test de arquitectura del dominio.

### Métricas (dataset completo, corte 2026-06-11)
- `d_calibrado`: 0.2435 · `log_loss`: 0.9212 · 49.444 partidos · 2,28 % con clamp.

## RF-002 — Predicción Elo + Davidson y calibración de d (2026-06-19)

### Añadido
- **Predictor Elo + Davidson** (`capa0_elo/predictor.py`): modelo Davidson simplificado con
  clamp + renormalización para mismatches extremos. Invariante de suma < 1e-6.
- **Calibrador rolling** (`capa0_elo/calibrador.py`): calibración de d (draw propensity)
  sobre training set histórico, reconstruyendo ratings rolling partido a partido.
  Optimización con `scipy.optimize.minimize_scalar`.
- **Módulo `_formulas.py`**: funciones compartidas `expected_score` y `actualizar_elo`
  extraídas del estimador para reuso entre estimador y calibrador.
- **CLI `elo calibrar`**: comando para calibrar d sobre dataset histórico.
- **CLI `predecir elo`**: comando para predecir W/D/L de un partido.
- **Tests**: 15 tests de predictor, 9 tests de calibrador, 1 test E2E de integración.
- **Cobertura**: 100% en archivos nuevos de capa0_elo.

### Métricas de calibración E2E (dataset real, corte 2022-01-01)
- `d_calibrado`: 0.2873
- `log_loss_final`: 0.9421
- `n_partidos_training`: 46,891
- `n_partidos_clampeados`: 1,243 (2.65%)
- `iteraciones`: 23

### Cambios estructurales
- `Capa0Predictor` como adapter sobre `predecir()`: implementa `CapaPredictiva`
  (Protocol) para compatibilidad con PipelineBuilder. Toma ratings y d en el
  constructor, mapea `ContextoPrediccion` → parámetros de `predecir()`.
- `expected_score` y `actualizar_elo` extraídas a `_formulas.py` (módulo privado)
  para reuso entre estimador y calibrador.
