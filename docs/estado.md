---
proyecto: Horizonte de Gol
tipo: motor de prediccion deportiva (CLI, libreria Python)
estado: activo
fase: F3·Construcción
ultimo_update: 2026-06-17
stack: Python 3.11+ · numpy/scipy/pandas · Pydantic v2 + PyYAML · Typer · pytest+Hypothesis · ruff+mypy+pip-audit
---
## Descripción

Motor de predicción de fútbol que combina ratings Elo, modelo Dixon-Coles de goles, factores circunstanciales (forma, H2H, descanso) y simulación Monte Carlo de torneos. Operable por CLI, 100% offline en el MVP.

---
ultimo_update: 2026-06-17
---

## Estado actual
- ✅ F1 cerrado (SRS v1.1)
- ✅ F2 cerrado ([[01-Proyectos/Lino/docs/F2_adr/ADR-001]] a [[ADR-004]])
- ✅ Scaffold validado e integrado
- ✅ Repo GitHub creado y push de F2
- ✅ RF-001 (EstimadorElo) implementado y commiteado
     - 49.477 partidos procesados, 336 equipos, 0.52s
     - Argentina #1 (2081), Spain #2 (2039), Brazil #4 (1974)
     - 39 tests passing, ruff + mypy --strict limpios
     - Cobertura 100% en capa0_elo + persistence

## Última sesión
2026-06-17 — Implementación completa de RF-001 con Cline. Algoritmo Elo
dict-based, loader con soporte para partidos futuros (Mundial 2026),
sanity check del Top 20 confirma validez semántica del modelo. Rating
medio = 1500.00 exacto (invariante).

## Próximo paso inmediato
RF-002 (PrediccionElo): calibrar parámetro d de draw propensity sobre el
training set, implementar predicción P(W)/P(D)/P(L) con modelo de Davidson,
reemplazar d_calibrado=0.0 placeholder en el JSON. Reutiliza todo lo de
RF-001.

## Backlog (priorizado)
1. [ ] RF-002: PrediccionElo (calibración d + predicción W/D/L)
2. [ ] RF-003: EstimadorDixonColes (MLE con time-decay)
3. [ ] RF-004: PrediccionDixonColes (matriz de goles)
4. [ ] RF-005/006/007: Factores Capa 2 (forma, H2H, descanso)
5. [ ] RF-009: Integrador (suma logits + softmax + desglose)
6. [ ] [[ADR-004]] impl: ClassificationEngine + tests
7. [ ] RF-010/011/012: Monte Carlo
8. [ ] RF-013: CLI pipeline completo
9. [ ] RF-014: Backtesting por capas

## Contexto para Claude
RF-002 listo para arrancar. Diseño matemático:
- Modelo de empates: Davidson — P_D = 2·d·sqrt(E_A·E_B)
- Calibración: scipy.optimize.minimize_scalar sobre log-loss del training set
- d esperado para fútbol internacional: ~0.25-0.35
- Reutilizar ratings.json existente; el flujo es leer ratings → calibrar d
  sobre el training set → reescribir JSON con d_calibrado real
- Train/test split temporal: definir punto de corte (probablemente
  2022-01-01: pre-Qatar para train, post para test eventual)