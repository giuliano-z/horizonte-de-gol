# Spec RF-002 — Predicción G/E/P con Elo + Davidson
*Módulo: Construir · Fecha: 2026-12-10 · Dueño: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [SRS RF-002](../F1_srs.md) · [ADR-002](../F2_adr/ADR-002-patron-capas-factores-pipeline.md) · [ADR-006](../F2_adr/ADR-006-dominio-sin-io-y-artefactos.md)*

## Para qué
Dar la probabilidad de ganar, empatar o perder de un partido entre dos selecciones a partir
de sus ratings Elo, con una propensión al empate `d` calibrada sobre datos históricos. Es la
Capa 0: la base más simple contra la que se comparan las demás capas en el backtest.

## Requisitos (EARS)
- **R1:** CUANDO se pide una predicción de Capa 0 para un partido, el sistema devuelve P(G), P(E) y P(P) con el modelo de Davidson: P(E) = 2·d·√(E_A·E_B), P(G) = E_A − P(E)/2, P(P) = E_B − P(E)/2.
- **R2:** el sistema suma la ventaja de local configurada (`capa0_elo.ventaja_local`, 100 por defecto) al rating del equipo local solo para el cálculo de E_A cuando la sede es `local`; en sede neutral no suma nada.
- **R3:** CUANDO dos equipos con el mismo rating juegan en sede neutral, el sistema devuelve P(G) = P(P) y P(E) = d.
- **R4:** CUANDO un equipo no tiene rating, el sistema usa el rating inicial configurado (1500) y la CLI lo avisa por stderr.
- **R5:** CUANDO se calibra `d`, el sistema reconstruye los ratings partido a partido (rolling: cada partido se evalúa con los ratings previos a él), usa solo partidos anteriores a la fecha de corte y minimiza el log-loss promedio.
- **R6:** CUANDO termina la calibración, el sistema persiste `d` junto a los ratings sin tocar el resto del artefacto, y devuelve la metadata: d, log-loss, cantidad de partidos, partidos con clamp, porcentaje, iteraciones y fecha de corte.
- **R7:** el `Capa0Predictor` exige ratings y `d` en su constructor (sin defaults) e implementa `CapaPredictiva`.
- **R8:** el dominio de Capa 0 no lee ni escribe archivos: el estimador y el calibrador reciben un DataFrame y devuelven datos; la persistencia vive en infraestructura.

## Comportamiento no deseado (obligatorio)
- **N1:** SI el artefacto de ratings no tiene `d` calibrado, ENTONCES el sistema rechaza la predicción con un error que indica correr `horizonte-de-gol elo calibrar`, sin devolver probabilidades.
- **N2:** SI `d` calibrado queda fuera de [0,15; 0,50], ENTONCES la calibración lanza `RuntimeError` (posible bug del pipeline) y no persiste nada.
- **N3:** SI `d` no está en (0, 1) o algún rating es ≤ 0 o no finito, ENTONCES el predictor lanza `ValueError` al construirse o al predecir.
- **N4:** SI el training set queda vacío para la fecha de corte, ENTONCES la calibración lanza `ValueError` con la fecha.
- **N5:** SI el optimizador no converge, ENTONCES la calibración lanza `RuntimeError` con el mensaje de scipy.
- **N6:** SI la diferencia de ratings es tan grande que P(G) o P(P) dan negativo, ENTONCES el sistema aplica clamp a 0 y renormaliza (es parte del modelo, no un error) y lo cuenta en la metadata.

## Fuera de alcance
- Ajuste por margen de victoria (RF-W01).
- Recalcular ratings con partidos posteriores a la fecha de corte durante un backtest.

## Validación con el usuario
| Requisito | Qué prueba el usuario | OK |
|---|---|---|
| R1/R3 | `horizonte-de-gol predecir elo --local Argentina --visitante Brazil --sede neutral` | |
| R5/R6 | `horizonte-de-gol elo calibrar --fecha-corte 2022-01-01` devuelve d entre 0,20 y 0,35 (con el dataset de ADR-005 da ~0,24) | |
| N1 | Predecir con un artefacto recién calculado sin calibrar falla con el comando a correr | |

## Dudas abiertas
- Ninguna.
