# Spec RF-013 y RF-014 — Pipeline completo y backtesting por capas
*Módulo: Construir · Fecha: 2026-12-10 · Dueño: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [SRS RF-013/014](../F1_srs.md) · [ADR-010](../F2_adr/ADR-010-backtesting-partidos-y-torneo.md) · [spec RF-010..012](RF-010-012-montecarlo.md)*

## Para qué
RF-013 junta todo en un comando: cada partido de un torneo con su predicción y desglose, y
el Monte Carlo del torneo. RF-014 responde la pregunta que hace creíble al proyecto: ¿cada
capa mejora de verdad la predicción, medida contra resultados que el modelo no vio?

## Requisitos (EARS)
- **R1 (RF-013):** `pipeline correr <torneo.yaml>` imprime, por cada partido de grupo, P(G)/P(E)/P(P), goles esperados, marcador más probable, marca de baja confianza y, en nivel 2, la base y el desglose por factor; al final, el resumen Monte Carlo (RF-012).
- **R2 (RF-013):** los partidos se predicen con el historial cortado en el inicio del torneo, igual que el Monte Carlo.
- **R3 (RF-014):** `backtest partidos --desde D [--hasta H] [--competicion C] [--niveles 0,1,2]` evalúa cada nivel sobre los mismos partidos jugados en [D, H) y reporta accuracy, Brier multiclase y log-loss, junto a la referencia uniforme (1/3 por resultado; su accuracy no aplica y va vacía).
- **R4 (RF-014):** los factores de Capa 2 de cada partido del test set miran solo partidos anteriores a su fecha.
- **R5 (RF-014):** el reporte se identifica con la fecha y hora en que se generó, la versión del paquete y la fecha de corte de cada artefacto, y se puede guardar con `--salida`.
- **R6 (RF-014, nivel 0+1+2+3):** `backtest torneo <torneo.yaml>` reconstruye la llave real desde el dataset (con `shootouts.csv` para los cruces empatados) y reporta, por nivel: P y puesto del campeón real, log-loss del campeón contra la referencia uniforme (ln N), P y puesto de la final real entre las 10 más frecuentes, y Brier por ronda contra la referencia sin modelo (la proporción real).
- **R7:** `elo calcular` guarda en el artefacto la fecha de corte de los ratings (`datos_hasta`).

## Comportamiento no deseado (obligatorio)
- **N1:** SI algún artefacto se entrenó con datos de la fecha de inicio del test o el torneo en adelante, ENTONCES el reporte incluye un aviso visible (también por stderr). No bloquea (SRS RF-014).
- **N2:** SI el artefacto de ratings no dice hasta cuándo se entrenó (artefacto viejo), ENTONCES se avisa que no se puede chequear la fuga.
- **N3:** SI algún equipo tiene P(campeón) = 0 exacta en las N simulaciones, ENTONCES el reporte de torneo lo lista como aviso de calibración.
- **N4:** SI no hay partidos en el rango, los niveles son inválidos o `--hasta` ≤ `--desde`, ENTONCES el comando falla con código 1 y el motivo.
- **N5:** SI los partidos reales no encajan con la llave (faltan, sobran, un equipo juega dos veces, una ronda no la forman los ganadores de la anterior) o un cruce empatado no tiene definición por penales, ENTONCES `backtest torneo` falla diciendo qué no encaja.
- **N6:** SI falta un artefacto, ENTONCES `pipeline` y `backtest` dicen qué comando correr (RF-013).
- **N7:** SI se pide la etiqueta reservada `uniforme` o un partido del test no tiene resultado, ENTONCES el evaluador lanza `ValueError`.

## Fuera de alcance
- Re-entrenar los artefactos durante el test set (backtest rolling): el reporte evalúa artefactos fijos.
- Curvas de calibración (reliability diagram): van con la sección "Cómo funciona" de la web.

## Resultado con el dataset real (artefactos con corte 2026-06-11)
| Test set | n | Uniforme | Capa 0 | 0+1 | 0+1+2 |
|---|---|---|---|---|---|
| Todo desde 2026-06-11 (log-loss) | 649 | 1,099 | 0,871 | 0,861 | **0,856** |
| Mundial 2026 (log-loss) | 104 | 1,099 | 0,851 | 0,851 | **0,818** |
| Mundial 2026 (accuracy) | 104 | — | 65,4 % | 65,4 % | **66,3 %** |

Torneo (100.000 simulaciones): el campeón real quedó 2º en los tres niveles. P(España campeón):
16,2 % (nivel 0), 8,8 % (0+1), 10,1 % (0+1+2), contra 2,1 % de la referencia uniforme. La final
real fue la más probable en los tres.

## Criterio de hecho
- [x] Requisitos y comportamiento no deseado con test (unitarios, integración y e2e)
- [x] Cobertura del dominio ≥ 80 % · ruff + mypy --strict limpios
- [ ] CI verde y revisor sin bloqueantes
