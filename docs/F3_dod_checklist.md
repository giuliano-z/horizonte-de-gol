# DoD Checklist — RF-002

- [x] Predictor implementado, total (sin estados de error para mismatches), invariante 1e-6 con assert.
- [x] Calibrador rolling implementado, devuelve metadata con n_partidos_clampeados.
- [x] Helper compartido de actualización Elo extraído a `_formulas.py`.
- [x] 25 tests passing (15 predictor + 9 calibrador + 1 E2E).
- [x] Cobertura 100% en archivos nuevos de capa0_elo.
- [x] Test E2E sobre dataset real: d ∈ [0.15, 0.50], porcentaje_clampeados < 10%.
- [x] ruff clean, mypy --strict clean (solo errores pre-existentes de stubs).
- [x] `hdg elo calibrar --help` y `hdg predecir elo --help` con descripción + ejemplo (RNF-007).
- [x] Calibración E2E manual: produce d razonable, JSON conserva todos los ratings de RF-001, d_calibrado actualizado.
- [x] CHANGELOG.md: entrada RF-002 con número de partidos clampeados observado.
- [x] Commit: feat(capa0): RF-002 prediccion Elo + calibracion d (Davidson, rolling).
