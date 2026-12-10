# ADR-010 — Backtesting: partidos por nivel y torneo como nivel 0+1+2+3

*Fecha: 2026-12-10 · Estado: aceptado · Decide: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [ADR-002](ADR-002-patron-capas-factores-pipeline.md) (cierra su deuda de RF-014) · [ADR-009](ADR-009-montecarlo-vectorizado-llave-terceros.md) · [spec RF-013/014](../specs/RF-013-014-pipeline-backtest.md)*

## Contexto
ADR-002 dejó abierta una deuda: en RF-014, ¿qué significa evaluar la configuración
"0+1+2+3"? El Monte Carlo no cambia la probabilidad de un partido; produce probabilidades
de torneo. Además, el SRS pide detectar el solapamiento entre entrenamiento y test, pero el
artefacto de ratings no guardaba su fecha de corte.

## Decisión
- **Dos backtests:** `backtest partidos` evalúa los niveles 0, 0+1 y 0+1+2 partido a partido
  (accuracy, Brier, log-loss) sobre el mismo test set, con la referencia uniforme al lado.
  `backtest torneo` es el nivel 0+1+2+3: corre el Monte Carlo de un torneo ya jugado y lo
  compara con lo que pasó (P del campeón real, final real y Brier por ronda).
- **Artefactos fijos:** se evalúan los artefactos tal cual están (entrenados hasta su fecha
  de corte). Los factores de Capa 2 sí ven los partidos del test anteriores a cada partido,
  porque eso se sabía al momento de jugarlo.
- **Fuga visible, no bloqueante:** cada artefacto expone su fecha de corte (`datos_hasta` en
  ratings, `fecha_referencia` en Dixon-Coles, `fecha_corte` en Capa 2). Si alguna es
  posterior al inicio del test, el reporte lo dice.
- **La llave real sale del dataset:** los partidos eliminatorios de la competición se
  ordenan por fecha y se reparten por ronda según la llave del YAML; cada ronda tiene que
  ser exactamente los ganadores de la anterior, y el partido por el tercer puesto se ignora.
  Los empates se resuelven con `shootouts.csv`. El YAML gana el campo `competicion` (nombre
  en el dataset).
- **Referencias honestas:** log-loss uniforme (ln 3 por partido, ln N para el campeón) y,
  por ronda, el Brier de predecir a todos la proporción real. Un modelo que no las supera no
  aporta.

## Alternativas
- **Monte Carlo por partido para "0+1+2+3":** da la misma P(G/E/P) que el nivel 2 con ruido
  de muestreo. Descartada.
- **Backtest rolling (re-entrenar cada bloque):** más fiel a producción, pero más lento y la
  calibración de Capa 2 ya lo hace internamente. Queda para cuando la web publique un
  historial de aciertos.
- **Bloquear si hay fuga:** el SRS lo pide como advertencia. Se respeta.

## Consecuencias
- (+) Una tabla comparable por construcción: mismo test set, mismas métricas, una fila por nivel.
- (+) La retro del Mundial 2026 tiene números que se pueden mostrar sin trampa.
- (−) Un Mundial es una sola realización: las métricas de torneo tienen mucha varianza y no
  alcanzan para elegir entre niveles. Se reportan como ilustración, no como prueba.

## Señal de cambio
- La web necesita "acertamos X de Y" en vivo: pasar a backtest rolling.
- Torneos con formato que el orden por fecha no puede reconstruir (rondas superpuestas, o un
  tercer puesto jugado el mismo día que la final o después: hoy falla con "Sobran partidos").
