---
proyecto: Horizonte de Gol
tipo: motor de prediccion de futbol de selecciones (libreria + CLI + web publica)
estado: activo
fase: F3 · Construcción (GZSM 2.0, módulo Construir) · modo autónomo
ultimo_update: 2026-12-10
stack: Python 3.11+ · numpy/scipy/pandas · Pydantic v2 + PyYAML · Typer · pytest+Hypothesis · ruff+mypy+pip-audit · (web) FastAPI
---

## Propósito (cerrado con Giuliano el 2026-12-10)
Proyecto con propósito, no negocio: pieza de portfolio de datos (estadística, Monte Carlo,
backtesting honesto, arquitectura limpia) para la búsqueda del primer empleo IT y para
LinkedIn, y para divertirse. A nombre de Giuliano, fuera de la marca Zelwex. Sin apuestas.

Alcance: cualquier partido de selecciones (fechas FIFA, amistosos, eliminatorias, Copa
América, Eurocopa, Mundial) y una web pública gratuita para "jugar" con las predicciones:
partido, ranking, torneos (primero la retro "¿lo vio venir?" del Mundial 2026), próximos
partidos con historial de aciertos, y cómo funciona/backtest. Deploy solo con OK de Giuliano.
Meta: primera semana de enero de 2027.

## Modo de trabajo
Modo autónomo desde 2026-12-10: Claude desarrolla, abre una rama y un PR por RF y mergea
con CI verde. Ideas nuevas o cambios de alcance se charlan antes. Ver [CLAUDE.md](../CLAUDE.md).

## Estado actual
- ✅ F1 cerrado (SRS v1.1). Pendiente SRS v1.2 con los requisitos de la web.
- ✅ F2 cerrado (ADR-001 a ADR-004). ADR-005: dataset martj42 (CC0) versionado en el repo.
- ✅ RF-001 (EstimadorElo).
- 🔄 Base GZSM: CI (GitHub Actions), CLAUDE.md, constitución, glosario, lint y tipos limpios.
- ⏳ RF-002: código existente, falta cerrarlo (Capa0Predictor con `ratings=None, d=0.3`
  por default, calibrador con I/O dentro del dominio, estimador importando infraestructura).

## Próximo paso inmediato
Cerrar RF-002: `Capa0Predictor` con ratings y d obligatorios, dominio sin I/O (estimador y
calibrador devuelven datos; la persistencia queda en infraestructura), guard
d ∈ [0.15, 0.50] con RuntimeError, error explícito si d no está calibrado.

## Backlog (priorizado)
1. [ ] RF-002: PrediccionElo (cierre)
2. [ ] RF-003: EstimadorDixonColes (MLE con time-decay, Elo como prior)
3. [ ] RF-004: PrediccionDixonColes (matriz de goles)
4. [ ] RF-005/006/007: factores Capa 2 (forma, H2H, descanso)
5. [ ] RF-009: integrador (suma de logits + softmax + desglose)
6. [ ] ADR-004 impl: ClassificationEngine
7. [ ] RF-010/011/012: Monte Carlo (grupos, llaves, resumen)
8. [ ] RF-013: CLI pipeline completo
9. [ ] RF-014: backtesting por capas
10. [ ] SRS v1.2 + web pública

## Ideas para después (no ahora)
F1 (ranking de autos, Plackett-Luce), mercados y cripto, riesgo país en año electoral,
Liga Argentina.

## Última sesión
2026-12-10 — Se cerró el propósito y el alcance con Giuliano. Base GZSM y CI en curso.
