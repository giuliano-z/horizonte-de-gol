# Spec RF-010 a RF-012 — Capa 3: Monte Carlo de torneo
*Módulo: Construir · Fecha: 2026-12-10 · Dueño: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [SRS RF-010..012](../F1_srs.md) · [ADR-004](../F2_adr/ADR-004-seleccion-mejores-terceros.md) · [ADR-009](../F2_adr/ADR-009-montecarlo-vectorizado-llave-terceros.md) · [spec RF-005..009](RF-005-009-capa2-factores.md)*

## Para qué
Las capas 0 a 2 predicen un partido. La Capa 3 juega el torneo entero muchas veces y cuenta:
cuántas veces cada equipo terminó primero de su grupo, pasó como mejor tercero, llegó a cada
ronda o salió campeón. Es la pieza que responde "¿quién gana el Mundial?" y la base de la
retro-predicción del Mundial 2026 ("¿lo vio venir?").

## Requisitos (EARS)
- **R1:** el sistema lee un torneo desde YAML (`data/torneos/*.yaml`): nombre, fecha de inicio, grupos, partidos de grupo con sede, criterios de clasificación y llave eliminatoria. El esquema lo valida Pydantic (infraestructura) y la coherencia, `DefinicionTorneo` (dominio).
- **R2 (RF-010):** el sistema sortea cada partido de grupo en dos pasos: el resultado G/E/P con la predicción final del pipeline (nivel 0, 1 o 2) y el marcador con la matriz Dixon-Coles condicionada a ese resultado.
- **R3 (RF-010):** el sistema ordena cada grupo con los criterios declarados en el YAML (`puntos`, `diferencia_goles`, `goles_a_favor`, `sorteo`), en ese orden.
- **R4 (RF-010, ADR-004):** CUANDO el torneo tiene mejores terceros, el sistema ordena a los terceros con `criterios_terceros` y clasifica a los primeros `mejores_terceros`.
- **R5 (RF-011):** el sistema ubica a los terceros clasificados en los cupos de la llave (`3ABCDF` = tercero de alguno de esos grupos) con una asignación determinista por combinación (ADR-009).
- **R6 (RF-011):** en cada cruce eliminatorio, P(a elimina a b) = P(G) + P(E) · (P(G en alargue) + P(E en alargue) · 0,5), con P(G)/P(E) del pipeline y el alargue de Dixon-Coles con tasas de gol a 1/3. Los penales son una moneda.
- **R7 (RF-011):** CUANDO un cruce tiene `pais_sede` y ese país juega, el sistema lo trata como local; si no, el cruce es neutral (la CLI avisa los países sede que no juegan, por si es un error de tipeo).
- **R8:** el sistema evalúa todos los partidos con la información disponible en la fecha de inicio del torneo: el historial de Capa 2 se corta ahí y no se actualiza con resultados simulados.
- **R9 (RF-012):** el sistema devuelve, por equipo: P(terminar 1º..4º del grupo), P(mejor tercero), P(clasifica), P(octavos), P(cuartos), P(semis), P(final), P(campeón), y las 10 finales más frecuentes. Se puede ordenar por cualquiera de esas columnas.
- **R10 (RNF-003):** CUANDO se corre dos veces con el mismo seed, el resultado es idéntico.
- **R11 (RNF):** 100.000 simulaciones del Mundial de 48 equipos corren en menos de 5 minutos sin GPU.
- **R12:** CUANDO los artefactos se entrenaron con datos posteriores al inicio del torneo, la CLI avisa por stderr que no es una predicción previa honesta. Se miran las fechas de Dixon-Coles y de la Capa 2; los ratings Elo no guardan fecha de corte (limitación conocida: en nivel 0 el aviso depende del artefacto Dixon-Coles, que siempre se carga).

## Comportamiento no deseado (obligatorio)
- **N1:** SI el YAML no existe, no parsea, tiene campos de más o tipos inválidos, ENTONCES `cargar_torneo` lanza `TorneoInvalidoError` con el archivo y el campo.
- **N2:** SI el torneo es incoherente (equipo en dos grupos, partido entre grupos, cantidad de partidos de grupo distinta de n(n−1)/2, criterio desconocido o sin `sorteo`, origen de llave inválido, `W` a un cruce posterior o repetido, posición de grupo usada dos veces, cruce cuyo ganador no sigue, rondas desordenadas o salteadas, última ronda distinta de la final, cupos de terceros distintos de `mejores_terceros`), ENTONCES `DefinicionTorneo` lanza `ValueError` al construirse, antes de simular.
- **N3:** SI el torneo pide `tarjetas` como criterio, ENTONCES el simulador lanza `ValueError`: no hay datos de tarjetas y no se inventan.
- **N4:** SI una combinación de terceros no entra en los cupos de la llave, ENTONCES el simulador lanza `ValueError` con la combinación.
- **N5:** SI un resultado tiene probabilidad > 0 y la matriz de marcadores no tiene masa para él, ENTONCES el simulador lanza `ValueError`.
- **N6:** SI falta el artefacto Dixon-Coles, ENTONCES `simular torneo` falla con `dixon-coles estimar`, aun en nivel 0 (el marcador y el alargue lo necesitan).
- **N7:** SI `n_simulaciones` < 1 o la columna de orden no existe, ENTONCES falla con `ValueError` (CLI: código 1 y mensaje).

## Fuera de alcance
- Desempates de grupo por enfrentamiento directo y fair play (no hay datos de tarjetas). Ver ADR-009.
- La tabla oficial del Anexo C de la FIFA para ubicar terceros: se usa una asignación determinista equivalente en estructura. Ver ADR-009.
- Torneos en curso (fijar resultados ya jugados y simular el resto).
- Actualizar forma, H2H y descanso dentro del torneo simulado.

## Resultado con el dataset real (corte 2026-06-11, 100.000 simulaciones, seed 42)
| Nivel | Favorito | Campeón real (España) | Final más probable | ~Tiempo |
|---|---|---|---|---|
| 0 (Elo) | Argentina 23,5 % | 2º, 16,2 % | España–Argentina, 7,7 % | 1,5 s |
| 1 (Dixon-Coles) | Argentina 18,9 % | 2º, 8,8 % | España–Argentina, 3,3 % | 1,3 s |
| 2 (+ factores) | Argentina 22,0 % | 2º, 10,1 % | España–Argentina, 4,4 % | 1,5 s |

La final real (España 1-0 Argentina, 19/07/2026) fue la final más probable en los tres niveles.

## Criterio de hecho
- [x] Requisitos con test (unitarios, integración sobre el Mundial real y e2e de la CLI)
- [x] Comportamiento no deseado con test
- [x] Cobertura del dominio ≥ 80 % · ruff + mypy --strict limpios
- [ ] CI verde y revisor sin bloqueantes
