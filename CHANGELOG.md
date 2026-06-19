# Changelog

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
