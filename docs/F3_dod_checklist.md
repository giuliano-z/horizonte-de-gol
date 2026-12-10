# DoD Checklist (por RF)

Un RF está hecho solo cuando todo esto está tildado en su PR.

- [ ] Spec en `docs/specs/RF-NNN-slug.md` con requisitos EARS y "Comportamiento no deseado".
- [ ] Un test por requisito y por cada N (comportamiento no deseado).
- [ ] Dominio sin I/O ni imports externos (`tests/unit/test_arquitectura.py` en verde).
- [ ] Ningún default que esconda un dato faltante; errores con mensaje específico.
- [ ] `ruff check`, `ruff format --check` y `mypy --strict` limpios.
- [ ] Cobertura del dominio ≥ 80 %.
- [ ] CLI con `--help`, descripción y ejemplo (RNF-007).
- [ ] ADR si hubo una decisión de arquitectura.
- [ ] CHANGELOG y `docs/estado.md` actualizados.
- [ ] Revisión de un agente aparte sin bloqueantes y CI en verde antes del merge.

## RF-002 (cierre, 2026-12-10)
- [x] Spec [RF-002](specs/RF-002-prediccion-elo.md) y [ADR-006](F2_adr/ADR-006-dominio-sin-io-y-artefactos.md).
- [x] `Capa0Predictor(parametros)` sin defaults; `ParametrosCapa0` valida d, ratings y ventaja.
- [x] Guard d ∈ [0,15; 0,50] con `RuntimeError`.
- [x] Estimador y calibrador sin I/O; persistencia en `ratings_store`.
- [x] Error explícito si d no está calibrado o el artefacto está corrupto.

## RF-003/004 (2026-12-10)
- [x] Spec [RF-003/004](specs/RF-003-004-dixon-coles.md) y [ADR-007](F2_adr/ADR-007-dixon-coles-map-ventana-prior-elo.md).
- [x] Gradiente analítico verificado contra diferencias finitas; recuperación de parámetros sintéticos.
- [x] Sin fuga de datos: partidos posteriores a la referencia no cambian el ajuste.
- [x] `Capa1Predictor(parametros)` sin defaults; builder falla explícito sin artefacto.
- [x] Artefacto faltante o corrupto → `ArtefactoNoDisponibleError` con el comando.

## RF-005..009 (2026-12-10)
- [x] Spec [RF-005..009](specs/RF-005-009-capa2-factores.md) y [ADR-008](F2_adr/ADR-008-capa2-coeficientes-calibrados.md).
- [x] Criterios del SRS de cada factor como tests (5 victorias, ≤2 cruces, techo de 7 días).
- [x] Integrador: base exacta sin factores, softmax exacto, desglose, P(E) = 0 falla.
- [x] Calibración sin fuga: base re-estimada por bloque con datos anteriores.
- [x] Factor sin coeficiente → error explícito; artefacto corrupto → error con el comando.

## RF-010..012 (2026-12-10)
- [x] Spec [RF-010..012](specs/RF-010-012-montecarlo.md) y [ADR-009](F2_adr/ADR-009-montecarlo-vectorizado-llave-terceros.md) (enmienda ADR-004).
- [x] `ClassificationEngine` con los tests de ADR-004 (sin terceros, DG, tarjetas, sorteo determinista).
- [x] YAML del Mundial 2026 cruzado contra el dataset: 72 partidos de grupo y 16 dieciseisavos.
- [x] Las 495 combinaciones de terceros tienen lugar en la llave.
- [x] Invariantes: P(campeón) suma 1, rondas no crecientes, mismo seed → mismo resultado.
- [x] 100.000 simulaciones del Mundial en ~1,5 s (RNF: < 5 min).
- [x] Torneo incoherente, `tarjetas` sin datos o Dixon-Coles faltante → error explícito.

## RF-013/014 (2026-12-10)
- [x] Spec [RF-013/014](specs/RF-013-014-pipeline-backtest.md) y [ADR-010](F2_adr/ADR-010-backtesting-partidos-y-torneo.md) (cierra la deuda de ADR-002).
- [x] Métricas con valores calculados a mano y piso para log(0).
- [x] Todos los niveles sobre el mismo test set, con referencia uniforme.
- [x] Aviso de fuga con la fecha de corte de cada artefacto (incluido Elo).
- [x] Llave real del Mundial 2026 reconstruida del dataset (penales y tercer puesto).
- [x] Aviso de P(campeón) = 0 exacta.
