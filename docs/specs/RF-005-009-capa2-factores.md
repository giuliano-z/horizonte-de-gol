# Spec RF-005 a RF-009 — Capa 2: forma, H2H, descanso e integración
*Módulo: Construir · Fecha: 2026-12-10 · Dueño: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [SRS RF-005..009](../F1_srs.md) · [ADR-002](../F2_adr/ADR-002-patron-capas-factores-pipeline.md) · [ADR-008](../F2_adr/ADR-008-capa2-coeficientes-calibrados.md) · [spec RF-003/004](RF-003-004-dixon-coles.md)*

## Para qué
La Capa 1 sabe cuán buenos son los equipos. La Capa 2 suma lo circunstancial: si vienen
bien, cómo les fue entre ellos y si llegan cansados. Cada factor mueve la probabilidad base
en espacio logit, y el desglose muestra cuánto movió cada uno. Los coeficientes se calibran
con datos: si un factor no aporta sobre Dixon-Coles, su coeficiente queda en ~0 y se ve.

## Requisitos (EARS)
- **R1 (RF-005):** el sistema calcula la forma de cada equipo como el promedio ponderado (pesos 1..N, el más reciente pesa N) de +1/0/−1 en sus últimos N = 5 partidos anteriores a la fecha; el valor del factor es forma_local − forma_visitante.
- **R2 (RF-005):** CUANDO un equipo no tiene partidos previos, su forma es 0.
- **R3 (RF-006):** el sistema calcula el H2H como (victorias local − victorias visitante) / n en los últimos M = 10 cruces anteriores a la fecha, sin importar quién fue local en cada uno.
- **R4 (RF-006):** CUANDO hay menos de 3 cruces, el valor del H2H es 0.
- **R5 (RF-007):** el sistema calcula el descanso de cada equipo como los días desde su último partido, con tope de 10 por equipo; el valor es la diferencia local − visitante, con techo en ±7, dividida por 7.
- **R6 (RF-007):** CUANDO alguno de los dos no tiene partido previo, el valor del descanso es 0.
- **R7:** cada factor traduce su valor x a delta_w = c·x y delta_l = −c·x, con c el coeficiente del factor.
- **R8 (RF-009):** el integrador convierte P_base a logits con el empate de referencia, suma los deltas de los factores aplicados y vuelve a probabilidades con softmax.
- **R9 (RF-009):** el desglose tiene una entrada por factor activo con su delta, si se aplicó y el cambio de P(G), P(E) y P(P) que produciría ese factor solo.
- **R10:** CUANDO se calibra la Capa 2 con una fecha de corte, el sistema toma los partidos de los 730 días previos, predice cada uno con una base Dixon-Coles estimada solo con datos anteriores a su bloque de 90 días, y elige los coeficientes que minimizan el log-loss.
- **R11:** el coeficiente de un factor sale del override de la config (`capa2_factores.coeficientes`) si existe, y si no del artefacto calibrado.
- **R12:** los factores ven solo partidos anteriores a la fecha del partido que se predice (`HistorialPartidos`).

## Comportamiento no deseado (obligatorio)
- **N1:** SI ningún factor está activo, o hay uno no registrado, ENTONCES la calibración lanza `ValueError`.
- **N2:** SI no hay partidos en la ventana de calibración, ENTONCES la calibración lanza `ValueError` con las fechas.
- **N3:** SI el optimizador no converge o un coeficiente queda en la cota ±3, ENTONCES la calibración lanza `RuntimeError` y no escribe nada.
- **N4:** SI un factor activo no tiene coeficiente (ni calibrado ni override), ENTONCES `PipelineBuilder` lanza `ValueError` con el comando a correr, en vez de usar un default.
- **N5:** SI P_base(E) = 0, ENTONCES el integrador lanza `ValueError` (no hay referencia para los logits). Si P_base(G) o P_base(P) es 0, queda en 0.
- **N6:** SI el factor plantel está activo sin fuente de datos, ENTONCES aporta delta 0 con `aplicado = false` y el desglose lo muestra (RF-008). Si se lo calibra, su coeficiente queda en 0 porque su valor siempre es 0.
- **N7:** SI el artefacto de Capa 2 falta o está corrupto, ENTONCES la carga lanza `ArtefactoNoDisponibleError` con `capa2 calibrar`.
- **N8:** SI el historial no viene en orden cronológico, ENTONCES `HistorialPartidos` lanza `ValueError`.

## Fuera de alcance
- RF-008 (plantel) con datos reales.
- Coeficientes distintos para delta_w y delta_l (un solo c por factor, antisimétrico).

## Resultado con el dataset real (corte 2026-06-11)
Ventana 2024-06-11 a 2026-06-11: 2.104 partidos, 9 re-estimaciones de la base, 3,6 s.
Coeficientes: h2h = 0,331, forma = 0,022, descanso = −0,011. La forma y el descanso no suman
nada sobre Dixon-Coles (que ya pondera lo reciente con el time-decay); el H2H sí.
Log-loss en la ventana: 0,868 → 0,863. Fuera de muestra (649 partidos después del corte):
0,861 → 0,856.

## Validación con el usuario
| Requisito | Qué prueba el usuario | OK |
|---|---|---|
| R10 | `horizonte-de-gol capa2 calibrar --fecha-corte 2026-06-11` | |
| R8/R9 | `horizonte-de-gol predecir completo --local Spain --visitante Argentina --sede neutral --fecha 2026-07-19` muestra base, final y desglose | |
| N4 | `predecir completo` sin calibrar la Capa 2 falla con el comando | |

## Dudas abiertas
- Ninguna bloqueante. Ver la interpretación del descanso en ADR-008 (tope de 10 días por equipo).
