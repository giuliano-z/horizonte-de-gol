# Spec RF-003 + RF-004 — Dixon-Coles: ataque, defensa y matriz de marcadores
*Módulo: Construir · Fecha: 2026-12-10 · Dueño: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [SRS RF-003/004](../F1_srs.md) · [ADR-006](../F2_adr/ADR-006-dominio-sin-io-y-artefactos.md) · [ADR-007](../F2_adr/ADR-007-dixon-coles-map-ventana-prior-elo.md) · [spec RF-002](RF-002-prediccion-elo.md)*

## Para qué
La Capa 0 solo dice quién es más fuerte. La Capa 1 modela los goles: cuánto ataca y cuánto
defiende cada selección, y de ahí sale la matriz completa de marcadores. Esa matriz es la que
después usa el Monte Carlo para desempatar grupos por diferencia de gol.

Se juntan los dos RF en una spec porque RF-004 no se puede probar sin RF-003 y comparten el
modelo (`_modelo.py`).

## Requisitos (EARS)
- **R1 (RF-003):** CUANDO se estima Dixon-Coles con una fecha de referencia, el sistema usa solo partidos jugados antes de esa fecha, cada uno ponderado por e^(−ξ·días), con ξ de la config (0,0019).
- **R2 (RF-003):** el sistema maximiza la verosimilitud Dixon-Coles ponderada con un prior N(0, σ²) sobre α y β (σ de la config) y devuelve α y β por equipo, más μ (intercepto), γ (ventaja de local) y ρ (corrección de marcadores bajos) globales. Ver la parametrización en ADR-007.
- **R3 (RF-003):** el sistema descarta del ajuste los partidos con peso menor a `peso_minimo_partido` (0,01 por defecto, unos 6,6 años).
- **R4 (RF-003):** CUANDO un equipo tiene menos de `min_partidos_para_estimacion` (5) partidos en la ventana, el sistema le asigna α y β de una regresión lineal sobre el Elo de los equipos estimados y lo marca `baja_confianza`.
- **R5 (RF-003):** el sistema guarda también unos parámetros `por_defecto` (la regresión evaluada en el rating inicial, siempre de baja confianza) para equipos que no aparecen en el artefacto.
- **R6 (RF-003):** las medias de α y de β de los equipos estimados son 0 (la escala la absorbe μ), y el resultado es determinista para la misma entrada.
- **R7 (RF-004):** CUANDO se pide una predicción de Capa 1, el sistema devuelve la matriz P(goles_local = i, goles_visitante = j) para i, j en 0..8 que suma 1, P(G), P(E), P(P) agregados de esa matriz y el marcador más probable.
- **R8 (RF-004):** el sistema aplica γ al equipo que juega en casa: al local con sede `local`, al segundo con sede `visitante`, a ninguno en sede neutral. La CLI expone `local` y `neutral` (igual que `predecir elo`); `visitante` se usa desde el dominio (fixtures de torneos).
- **R9 (RF-004):** CUANDO alguno de los dos equipos es de baja confianza o desconocido, la matriz lo indica (`baja_confianza = true`) y la CLI avisa del desconocido por stderr.
- **R10:** el `Capa1Predictor` exige los parámetros en el constructor e implementa `CapaPredictiva`; `PipelineBuilder` lo arma con `ArtefactosModelo.capa1`.

## Comportamiento no deseado (obligatorio)
- **N1:** SI no hay partidos antes de la fecha de referencia, o ninguno supera el peso mínimo, ENTONCES la estimación lanza `ValueError` con la fecha y no escribe nada.
- **N2:** SI quedan menos de 2 equipos con partidos suficientes, ENTONCES la estimación lanza `ValueError`.
- **N3:** SI el optimizador no converge, o ρ termina pegado a la cota ±0,5, ENTONCES la estimación lanza `RuntimeError` (no warning) y no escribe nada.
- **N4:** SI un equipo nunca recibió goles en sus partidos, ENTONCES su β queda finito gracias al prior (sin el prior, la MLE se iría a infinito).
- **N5:** SI `tipo_sede` tiene un valor que no es `local`, `neutral` ni `visitante`, ENTONCES la estimación lanza `ValueError`.
- **N6:** SI τ queda negativo (λ muy alto y ρ negativo), ENTONCES la verosimilitud lo recorta a 10⁻¹⁰ y la matriz a 0 antes de renormalizar; no es un error.
- **N7:** SI se pide nivel ≥ 1 en el pipeline sin artefacto de Capa 1, ENTONCES `PipelineBuilder` lanza `ValueError` indicando correr `dixon-coles estimar`.
- **N8:** SI el artefacto JSON falta o está corrupto (campos faltantes, ρ fuera de rango, `baja_confianza` no booleano), ENTONCES la carga lanza `ArtefactoNoDisponibleError` con el comando para regenerarlo.

## Fuera de alcance
- Ponderar por tipo de torneo (amistoso vs. oficial).
- Re-estimar Dixon-Coles partido a partido dentro de un backtest (se estima una vez por fecha de corte).
- Inflar empates más allá de lo que da ρ (eso es trabajo de la Capa 2).

## Resultado con el dataset real (corte 2026-06-11)
6.172 partidos en la ventana, 217 equipos estimados, 120 de baja confianza, 0,2 s.
μ = 0,097, γ = 0,240, ρ = −0,070. Top por α + β: Argentina, España, Marruecos, Japón, Inglaterra.
Fuera de muestra (649 partidos entre el corte y 2026-11-17): log-loss 0,861 contra 0,871 de la
Capa 0, Brier 0,504 contra 0,511, accuracy 62,1 % contra 62,9 %.

## Validación con el usuario
| Requisito | Qué prueba el usuario | OK |
|---|---|---|
| R1–R6 | `horizonte-de-gol dixon-coles estimar --fecha-corte 2026-06-11` muestra γ ≈ 0,24 y ρ ≈ −0,07 | |
| R7–R9 | `horizonte-de-gol predecir dc --local Spain --visitante Argentina --sede neutral` devuelve matriz 9×9, marcador más probable y probabilidades | |
| N8 | `predecir dc` sin haber estimado falla con el comando a correr | |

## Dudas abiertas
- Ninguna bloqueante. Si el backtest (RF-014) muestra que la ventana de 6,6 años es corta para
  selecciones que juegan poco, revisar `peso_minimo_partido` (señal de cambio en ADR-007).
