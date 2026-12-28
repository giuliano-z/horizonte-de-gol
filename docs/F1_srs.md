# SRS — Horizonte de Gol

**Versión:** 1.4 · **Fecha:** 2026-12-28
**Metodología:** GZSM v1.0 — Fase F1 (Ingeniería de Requerimientos)
**Modo GZSM:** A — Estratégico
**Estado:** Cerrado. Secciones 1-7 completas (ver "Estado del documento" al pie).
**Cambios v1.4:** pronósticos automáticos (§3.4, RF-023 a RF-025). Un proceso descarga
resultados de internet, sin API keys, y la web lee un registro público (enmienda a RNF-012).
Los datos de clubes pasan a una fuente con licencia abierta. Ver ADR-014 y ADR-015.
**Cambios v1.3:** clubes argentinos en la web (§3.3, RF-020 y RF-021): partido destacado
con probabilidades de 90 minutos, alargue y penales, y ranking Elo de clubes. Ver ADR-013.
**Cambios v1.2:** web pública de solo lectura (§3.2, RF-015 a RF-019), RNF-010 a RNF-013,
§5 OWASP revisado para un servicio expuesto, alcance ampliado a cualquier partido de
selecciones. Ver ADR-011.
**Cambios v1.1:** RF-010 ampliado (selección de mejores terceros, formato 48 equipos);
RF-014 ampliado (validación zero-probability); sección 1 con definición "Mejores
Terceros"; sección 7 con Won't Have explícito para MVP (margen de victoria,
cuotas de apuestas, actualización en tiempo real). Ver ADR-004.

---

## 1. Introducción

**Propósito:** especificar el motor de predicción de resultados deportivos de Horizonte de Gol — un sistema que combina ratings Elo, un modelo Dixon-Coles de goles, factores circunstanciales (forma, H2H, descanso, valor de plantel) y simulación Monte Carlo de torneos, operable completamente por CLI.

**Alcance de esta versión (MVP):** el motor completo (Capas 0 a 3) corriendo por CLI sobre datasets históricos offline, sin dependencia de API keys, validable mediante un modo de backtesting por capas. Desde la v1.2, además, una web pública gratuita y de solo lectura (§3.2) que muestra predicciones de cualquier partido de selecciones (fechas FIFA, amistosos, eliminatorias, Copa América, Eurocopa, Mundial), el ranking, la retro del Mundial 2026 y el backtest.

**Definiciones:**
- **Capa 0:** predicción basada en ratings Elo.
- **Capa 1:** predicción basada en el modelo Dixon-Coles (goles esperados).
- **Capa 2:** factores circunstanciales integrados sobre la probabilidad de Capa 1 mediante ajustes en espacio logit.
- **Capa 3:** simulación Monte Carlo de torneo (fase de grupos + eliminatorias) a partir de las probabilidades de Capa 2.
- **Delta logit (Δ):** ajuste aditivo en espacio logit que un factor de Capa 2 aporta a la probabilidad base.
- **Mejores Terceros:** en torneos con formato de clasificación por mejores terceros (ej. Mundial 2026: 12 grupos de 4 equipos), los equipos que finalizan terceros en su grupo y avanzan a la fase eliminatoria, seleccionados del total de equipos en tercer lugar mediante criterios de desempate configurables. Ver RF-010 para el algoritmo de selección.

---

## 2. Descripción general

**Perspectiva del producto:** motor predictivo ejecutable por línea de comandos y, desde la v1.2, expuesto en una web pública de solo lectura. Proyecto personal de portfolio: sin apuestas ni monetización.

**Funciones principales:**
- Calcular y mantener ratings Elo de equipos a partir de históricos.
- Estimar parámetros Dixon-Coles (ataque/defensa/correlación/local) por equipo.
- Calcular factores circunstanciales (forma, H2H, descanso, valor de plantel) y su impacto en la predicción.
- Integrar todas las capas en una probabilidad final W/D/L con desglose por factor.
- Simular torneos completos vía Monte Carlo y producir probabilidades de avance/campeón.
- Evaluar el desempeño del sistema por capas mediante backtesting (accuracy, Brier Score, Log-Loss).

**Usuarios:** Giuliano (desarrollador, usa el CLI) y visitantes anónimos de la web (v1.2), sin cuentas.

**Restricciones generales:** sin API keys; la CLI y el build trabajan con datasets versionados y offline, y desde la v1.4 un proceso programado descarga resultados (RF-024); la web es HTML renderizado en el servidor, sin base de datos ni cuentas.

---

## 3. Requerimientos Funcionales (RF)

### RF-001: Cálculo de ratings Elo a partir de resultados históricos

```
Descripción:    El sistema debe permitir calcular y actualizar los ratings Elo
                de los equipos a partir de un histórico de resultados de
                partidos (fecha, equipo local, equipo visitante, marcador,
                tipo de sede: local/visitante/neutral).
Actor:          Sistema (proceso ejecutado vía CLI)
Precondición:   Existe un dataset de partidos históricos con equipos, fechas,
                marcadores y tipo de sede, ordenable cronológicamente.
Postcondición:  Cada equipo presente en el dataset tiene un rating Elo
                numérico actualizado hasta la fecha del último partido
                procesado.
Parámetros:     Rating inicial = 1500 (equipos nuevos).
                K = 32 (fijo).
                Ventaja de local = +100 puntos Elo aplicados al equipo local
                únicamente para el cálculo del resultado esperado (no se
                suman al rating real). Si el partido es en sede neutral, el
                ajuste es 0.
                Sin ajuste por margen de victoria — el resultado se trata
                únicamente como W/D/L. (Deuda técnica deliberada; ver §7
                Won't Have RF-W01 para justificación.)
Criterio:       Dado un dataset histórico con N partidos ordenados
                cronológicamente, cuando se ejecuta el comando de cálculo de
                Elo, entonces el sistema procesa los N partidos en orden,
                aplica el ajuste de local según el tipo de sede de cada
                partido, actualiza el rating de ambos equipos con K=32 según
                la fórmula Elo estándar, y al finalizar devuelve una tabla
                equipo→rating con un valor numérico para cada equipo que jugó
                al menos un partido. Dado un equipo que no aparece en el
                dataset, cuando se consulta su rating, entonces el sistema
                devuelve 1500 sin error.
Prioridad:      Must Have
Dependencias:   Ninguna — es la base de la Capa 0.
```

### RF-002: Predicción de partido basada en ratings Elo

```
Descripción:    El sistema debe permitir obtener, para un partido dado entre
                dos equipos (con su tipo de sede), las probabilidades de
                victoria/empate/derrota calculadas a partir de la diferencia
                de sus ratings Elo (RF-001), usando un modelo de draw
                propensity calibrada.
Actor:          Usuario (vía CLI)
Precondición:   Ambos equipos tienen un rating Elo calculado (RF-001). Existe
                un parámetro de draw propensity (d) calibrado sobre el
                dataset de entrenamiento.
Postcondición:  Se devuelve una distribución de probabilidad P(W_A), P(D),
                P(W_B) que suma 1.0.
Calibración:    El parámetro d se calibra una sola vez sobre el dataset de
                entrenamiento, minimizando el log-loss de las predicciones
                Elo+d contra los resultados reales. El valor calibrado de d
                queda persistido junto con la tabla de ratings.
Criterio:       Dado un partido entre el Equipo A (Elo=1750, local, ventaja
                +100) y el Equipo B (Elo=1620, visitante), cuando se ejecuta
                la predicción, entonces P(W_A)+P(D)+P(W_B) = 1.0 (± 0.001) y
                P(W_A) > P(W_B). Dado un partido en sede neutral entre dos
                equipos con Elo idéntico, cuando se ejecuta la predicción,
                entonces P(W_A) = P(W_B) y P(D) = d (dentro de un margen
                razonable). Dado que no existe un valor de d calibrado, cuando
                se ejecuta el comando, entonces el sistema informa el error
                correspondiente sin devolver una predicción inválida.
Prioridad:      Must Have
Dependencias:   RF-001
```

### RF-003: Estimación de parámetros de ataque/defensa por equipo (Dixon-Coles)

```
Descripción:    El sistema debe permitir estimar, para cada equipo, un
                parámetro de ataque (α) y un parámetro de defensa (β), junto
                con un parámetro global de correlación de resultados bajos (ρ)
                y un parámetro de ventaja de local (γ), a partir del
                histórico de marcadores, según el modelo Dixon-Coles.
Actor:          Sistema (proceso ejecutado vía CLI)
Precondición:   Existe un dataset histórico de partidos con marcadores
                completos (goles de cada equipo) y fechas.
Postcondición:  Cada equipo con suficientes partidos tiene parámetros α y β
                estimados, y existen valores globales de ρ y γ.
Parámetros:     Time-decay exponencial con ξ = 0.0019 — cada partido se
                pondera por e^(-ξ·t), t = días desde el partido a la fecha de
                referencia. Estimación por máxima verosimilitud (MLE) sobre
                los goles observados, ponderados por el decay.
Fallback:       Dado un equipo con menos de 5 partidos en el dataset, cuando
                se estiman sus parámetros α/β, entonces el sistema usa el
                rating Elo (RF-001) de ese equipo como prior para inicializar
                α/β, y lo marca como "estimación de baja confianza".
Criterio:       Dado un dataset histórico con suficientes partidos para todos
                los equipos de interés, cuando se ejecuta el comando de
                estimación, entonces el sistema devuelve una tabla
                equipo→(α, β) y los valores globales ρ y γ, todos numéricos.
                Dado un equipo con menos de 5 partidos, cuando se ejecuta la
                estimación, entonces el sistema usa su Elo como prior y marca
                su estimación como baja confianza.
Prioridad:      Must Have
Dependencias:   RF-001 (para el fallback de equipos con pocos datos)
```

### RF-004: Predicción de partido basada en Dixon-Coles (Capa 1)

```
Descripción:    El sistema debe permitir obtener, para un partido dado, la
                distribución completa de probabilidades de marcador (matriz
                goles_A x goles_B), las probabilidades agregadas W/D/L, y el
                marcador más probable, usando los parámetros Dixon-Coles
                (RF-003) de ambos equipos.
Actor:          Usuario (vía CLI)
Precondición:   Ambos equipos tienen parámetros α/β estimados (RF-003), y
                existen los parámetros globales ρ y γ.
Postcondición:  Se devuelve: (a) una matriz de probabilidades P(goles_A=i,
                goles_B=j) para i,j en [0,8], (b) P(W), P(D), P(L) agregados
                a partir de esa matriz (suman 1.0), y (c) el marcador (i,j)
                con mayor probabilidad individual.
Criterio:       Dado dos equipos con α/β estimados y los valores globales
                ρ/γ, cuando se ejecuta la predicción Dixon-Coles para un
                partido entre ellos, entonces la matriz de probabilidades
                suma 1.0 (± 0.001), P(W)+P(D)+P(L) = 1.0 (± 0.001) consistente
                con la matriz, y el marcador más probable es válido (i,j ≥ 0).
                Dado un equipo marcado como "baja confianza" (RF-003), cuando
                se genera la predicción, entonces el output incluye esa
                indicación.
Prioridad:      Must Have
Dependencias:   RF-003
```

### RF-005: Factor "forma reciente"

```
Descripción:    El sistema debe calcular, para cada equipo, un indicador de
                forma reciente basado en sus últimos 5 partidos (ponderados
                por recencia), y traducirlo a un delta logit (Δ_w, Δ_l)
                aplicable a la probabilidad base (RF-004).
Actor:          Sistema (módulo de Capa 2)
Precondición:   Existe al menos 1 partido previo del equipo (si hay 0, el
                factor es neutro).
Postcondición:  Se devuelve, para cada equipo, un valor de forma normalizado
                en [-1, +1] y su delta logit correspondiente.
Parámetros:     N = 5 últimos partidos. Victoria=+1, empate=0, derrota=-1,
                ponderados por recencia. Coeficiente de mapeo forma→logit
                configurable.
Criterio:       Dado un equipo con sus últimos 5 partidos siendo 5 victorias,
                cuando se calcula el factor, entonces el valor de forma es
                +1.0 y el delta logit resultante es positivo (favorece a ese
                equipo). Dado un equipo sin partidos previos, cuando se
                calcula el factor, entonces el valor de forma es 0 y el delta
                logit es 0.
Prioridad:      Must Have
Dependencias:   Ninguna (usa el dataset histórico de RF-001)
```

### RF-006: Factor "historial Head-to-Head (H2H)"

```
Descripción:    El sistema debe calcular, para un partido entre dos equipos
                específicos, un delta logit (Δ_w, Δ_l) basado en el historial
                de enfrentamientos directos entre ambos.
Actor:          Sistema (módulo de Capa 2)
Precondición:   Existe un historial de enfrentamientos directos entre los dos
                equipos (puede ser 0).
Postcondición:  Se devuelve un delta logit basado en el % de victorias de
                cada equipo en los últimos M enfrentamientos directos
                disponibles (M ≤ 10).
Parámetros:     M = 10 enfrentamientos más recientes (o todos si hay menos).
                Umbral mínimo de evidencia = 3 enfrentamientos.
Criterio:       Dado un par de equipos con 8 enfrentamientos directos donde el
                Equipo A ganó 6, cuando se calcula el factor H2H, entonces el
                delta logit favorece al Equipo A proporcionalmente a esa
                diferencia. Dado un par con 2 o menos enfrentamientos
                registrados, cuando se calcula el factor, entonces el delta
                logit es 0 (Δ_w = Δ_l = 0) por evidencia insuficiente.
Prioridad:      Must Have
Dependencias:   Ninguna (usa el dataset histórico de RF-001)
```

### RF-007: Factor "descanso/fatiga"

```
Descripción:    El sistema debe calcular, para un partido entre dos equipos,
                un delta logit (Δ_w, Δ_l) basado en la diferencia de días de
                descanso desde el último partido de cada equipo hasta la
                fecha del partido a predecir.
Actor:          Sistema (módulo de Capa 2)
Precondición:   Se conoce la fecha del partido anterior de cada equipo (si no
                hay partido anterior, se asume descanso neutro).
Postcondición:  Se devuelve un delta logit en función de la diferencia de
                días de descanso entre ambos equipos.
Parámetros:     Función lineal con techo: la ventaja de descanso aumenta
                linealmente hasta una diferencia de 7 días, a partir de la
                cual el delta se mantiene constante. Coeficiente de mapeo
                configurable.
Criterio:       Dado un partido donde el Equipo A descansó 6 días y el Equipo
                B descansó 2 días, cuando se calcula el factor, entonces el
                delta logit favorece al Equipo A proporcionalmente a la
                diferencia de 4 días. Dado que ambos equipos tienen igual
                descanso, cuando se calcula el factor, entonces el delta es 0.
                Dado una diferencia mayor a 7 días, cuando se calcula el
                factor, entonces el delta es igual al de una diferencia de
                exactamente 7 días (techo aplicado).
Prioridad:      Must Have
Dependencias:   Ninguna (usa el dataset histórico de RF-001)
```

### RF-008: Factor "valor de plantel / lesiones" (Transfermarkt)

```
Descripción:    El sistema debe calcular, para un partido entre dos equipos,
                un delta logit (Δ_w, Δ_l) basado en la diferencia de valor de
                mercado del plantel disponible (excluyendo lesionados/
                suspendidos) de cada equipo.
Actor:          Sistema (módulo de Capa 2)
Precondición:   Existe una fuente de datos de valor de mercado y
                disponibilidad de jugadores (Transfermarkt u otra), integrada
                vía scraping o API.
Postcondición:  Se devuelve un delta logit en función de la diferencia
                relativa de valor de plantel disponible entre ambos equipos.
Criterio:       Dado un partido donde el Equipo A tiene un plantel disponible
                valuado en el doble que el Equipo B, cuando se calcula este
                factor, entonces el delta logit favorece al Equipo A
                proporcionalmente a esa diferencia relativa. Dado que la
                fuente de datos no está disponible o configurada, cuando se
                ejecuta el pipeline completo (RF-013), entonces este factor se
                omite (delta = 0) sin generar error, y el output indica
                explícitamente que no fue aplicado.
Prioridad:      Should Have
Dependencias:   Ninguna funcionalmente; requiere infraestructura de datos no
                configurada al momento de F1 (scraping Transfermarkt). Su
                ausencia no bloquea RF-009 ni RF-013.
```

### RF-009: Integración de factores activos sobre la probabilidad base

```
Descripción:    El sistema debe combinar la probabilidad base (RF-004,
                Dixon-Coles) con los deltas logit de todos los factores
                activos de Capa 2 (RF-005, RF-006, RF-007, y RF-008 si está
                disponible), produciendo una probabilidad final W/D/L y un
                desglose de la contribución de cada factor.
Actor:          Sistema / Usuario (vía CLI)
Precondición:   Existe una probabilidad base válida (RF-004) y los deltas
                logit de los factores de Capa 2 aplicables al partido.
Postcondición:  Se devuelve P_final(W), P_final(D), P_final(L) que suman 1.0,
                junto con una tabla de desglose que muestra, para cada factor
                activo, su delta logit y su contribución aproximada al cambio
                de probabilidad respecto a la base.
Mecánica:       (1) Convertir P_base a logits multinomiales con el empate como
                categoría de referencia. (2) Sumar los deltas de todos los
                factores activos. (3) Reconvertir a probabilidades vía
                softmax. (4) Generar la tabla de desglose.
Criterio:       Dado P_base(W)=0.50, P_base(D)=0.25, P_base(L)=0.25, y un único
                factor activo con Δ_w=+0.3, Δ_l=0, cuando se integra, entonces
                P_final(W) > P_base(W) y P_final(W)+P_final(D)+P_final(L) =
                1.0 (± 0.001). Dado que ningún factor de Capa 2 está activo
                (todos los deltas = 0), cuando se integra, entonces P_final =
                P_base exactamente. Dado el caso anterior con un factor
                activo, cuando se solicita el desglose, entonces la tabla
                muestra el nombre del factor, su delta y cuánto modificó la
                probabilidad final respecto a la base.
Prioridad:      Must Have
Dependencias:   RF-004, RF-005, RF-006, RF-007 (RF-008 opcional)
```

### RF-010: Simulación Monte Carlo — fase de grupos (con selección de mejores terceros)

```
Descripción:    El sistema debe simular la fase de grupos de un torneo usando
                las probabilidades integradas (RF-009) de cada partido del
                fixture, repitiendo la simulación N veces (default 100.000)
                para obtener probabilidades de clasificación por equipo.
                Incluye el algoritmo de selección de mejores terceros cuando
                el criterio configurado lo requiere (ej. formato 48 equipos
                del Mundial 2026: 12 grupos, 8 de 12 terceros clasifican).
Actor:          Usuario (vía CLI)
Precondición:   Existe una definición del torneo (grupos, equipos, fixture de
                fase de grupos) en formato configurable (JSON/YAML), y
                probabilidades integradas (RF-009) para cada partido de esa
                fase. El JSON/YAML del torneo incluye el criterio de
                clasificación: cuántos primeros, segundos y mejores terceros
                clasifican, junto con el orden de criterios de desempate.
Postcondición:  Para cada equipo, se devuelve la probabilidad de quedar
                primero, segundo, tercero o cuarto en su grupo, y la
                probabilidad de clasificar según el criterio configurado
                (incluyendo la vía de mejores terceros si aplica).
Parámetros:     N simulaciones = 100.000 (default, configurable). Seed
                configurable (default 42 para test, aleatorio en producción).
                Algoritmo de selección de mejores terceros (cuando
                mejores_terceros > 0 en la config):
                  (1) Recolectar todos los equipos en tercer lugar de su
                      grupo al finalizar la fase de grupos.
                  (2) Ordenar por los criterios de desempate configurados en
                      el JSON/YAML. El orden por defecto es: puntos →
                      diferencia de goles → goles a favor → tarjetas
                      (menor = mejor, fair play) → sorteo con seed
                      configurable.
                  (3) Seleccionar los N mejores según la cantidad configurada
                      (ej. los 8 mejores de 12).
                El sorteo como desempate final usa el RNG seeded de la
                simulación activa, garantizando reproducibilidad (RNF-003).
Criterio:       Dado un grupo de 4 equipos con probabilidades integradas para
                sus 6 partidos, cuando se ejecuta la simulación con N=100.000
                y seed=42, entonces el sistema devuelve, para cada equipo,
                P(1ro), P(2do), P(3ro), P(4to) que suman 1.0 (± 0.01), y
                P(clasifica) consistente con el criterio configurado. Dado que
                se ejecuta la misma simulación dos veces con el mismo seed,
                cuando se comparan los resultados, entonces son idénticos.
                Dado un torneo de 12 grupos con clasificación por mejores
                terceros (N=8 de 12), cuando se ejecuta la simulación,
                entonces: en cada simulación exactamente 8 terceros son
                seleccionados, los criterios de desempate se aplican en el
                orden configurado, el sorteo como desempate final usa el seed
                de la simulación activa, y la suma de P(clasifica como mejor
                tercero) sobre todos los equipos terceros es igual a 8 (la
                cantidad configurada de mejores terceros que clasifican),
                dentro de tolerancia de simulación (± 0.05 por el N=100k).
Prioridad:      Must Have
Dependencias:   RF-009, ADR-004
```

### RF-011: Simulación Monte Carlo — fase eliminatoria (bracket)

```
Descripción:    El sistema debe simular la fase eliminatoria de un torneo a
                partir de los clasificados de la fase de grupos (RF-010) o de
                un bracket inicial dado, usando las probabilidades integradas
                (RF-009) para cada cruce posible, repitiendo la simulación N
                veces para obtener probabilidades de avance por ronda.
Actor:          Usuario (vía CLI)
Precondición:   Existe una definición del bracket (estructura de cruces por
                ronda) en formato configurable, y para cada cruce posible
                puede calcularse una probabilidad integrada (RF-009) entre los
                dos equipos involucrados.
Postcondición:  Para cada equipo, se devuelve la probabilidad de alcanzar
                cada ronda del bracket (octavos, cuartos, semis, final,
                campeón), consistente con las probabilidades de clasificación
                de RF-010 cuando el bracket depende de ellas.
Parámetros:     N simulaciones = 100.000 (default, configurable). Seed
                configurable (default 42 para test).
Criterio:       Dado un bracket de 16 equipos con probabilidades integradas
                definibles para cada cruce posible, cuando se ejecuta la
                simulación con N=100.000 y seed=42, entonces el sistema
                devuelve, para cada equipo, P(llega a octavos) ... P(campeón),
                todas en [0,1], y la suma de P(campeón) de todos los equipos
                es 1.0 (± 0.01). Dado el mismo bracket y seed, cuando se
                ejecuta dos veces, entonces los resultados son idénticos.
Prioridad:      Must Have
Dependencias:   RF-009, RF-010 (si el bracket depende de la fase de grupos)
```

### RF-012: Probabilidades agregadas por equipo (resumen de torneo)

```
Descripción:    El sistema debe consolidar las salidas de RF-010 y RF-011 en
                un resumen por equipo: probabilidad de clasificar, de llegar
                a cada ronda eliminatoria, y de ser campeón.
Actor:          Usuario (vía CLI)
Precondición:   Existen resultados de RF-010 y/o RF-011 para el torneo.
Postcondición:  Se devuelve una tabla equipo → {P(clasifica), P(octavos),
                P(cuartos), P(semis), P(final), P(campeón)}, ordenable por
                cualquiera de esas columnas.
Criterio:       Dado los resultados de RF-010 y RF-011 para un torneo de 32
                equipos, cuando se solicita el resumen agregado, entonces el
                sistema devuelve una tabla con 32 filas, con las 6
                probabilidades mencionadas, todas en [0,1], y la suma de la
                columna P(campeón) es 1.0 (± 0.01). Dado que se solicita
                ordenar por P(campeón) descendente, cuando se aplica el orden,
                entonces el equipo con mayor P(campeón) aparece primero.
Prioridad:      Must Have
Dependencias:   RF-010, RF-011
```

### RF-013: Comando CLI — pipeline completo para un fixture

```
Descripción:    El sistema debe ofrecer un comando único que, dado un fixture
                (lista de partidos a predecir), ejecute el pipeline completo
                (Capas 0-3 con los factores disponibles) y muestre por
                consola: para cada partido, P(W), P(D), P(L), scoreline más
                probable y desglose de factores (RF-009); y para el torneo,
                el resumen agregado (RF-012).
Actor:          Usuario (vía CLI)
Precondición:   Existen ratings Elo (RF-001), parámetros Dixon-Coles (RF-003),
                y la definición del torneo/fixture (RF-010/011).
Postcondición:  Se imprime por consola (y/o se exporta a CSV/JSON, a definir
                en F2) el output de cada partido y el resumen del torneo.
Criterio:       Dado un fixture con al menos 1 partido y todas las
                precondiciones cumplidas, cuando se ejecuta el comando
                principal, entonces el sistema imprime, para cada partido,
                P(W)+P(D)+P(L)=1.0 (±0.001) con su desglose de factores, y al
                finalizar imprime el resumen agregado de torneo (RF-012) si el
                fixture cubre un torneo completo. Dado que falta alguna
                precondición, cuando se ejecuta el comando, entonces el
                sistema informa qué paso previo falta ejecutar, sin fallar
                silenciosamente.
Prioridad:      Must Have
Dependencias:   RF-001 a RF-012
```

### RF-014: Modo de evaluación/backtesting por capas

```
Descripción:    El sistema debe permitir ejecutar el pipeline de predicción
                sobre un conjunto fijo de partidos históricos con resultado
                conocido (test set, separado del dataset de entrenamiento),
                habilitando únicamente las capas ya implementadas (0 / 0+1 /
                0+1+2 / 0+1+2+3), y generar un reporte de métricas de
                desempeño (accuracy W/D/L, Brier Score, Log-Loss) para esa
                configuración.
Actor:          Usuario (vía CLI)
Precondición:   Existe un test set de M partidos con resultado real conocido,
                sin overlap temporal con el dataset usado para calcular Elo
                (RF-001) y Dixon-Coles (RF-003). Las capas a evaluar están
                implementadas.
Postcondición:  Se genera un reporte con accuracy, Brier Score y Log-Loss para
                la configuración indicada, identificado por fecha/versión para
                permitir comparación con reportes anteriores.
Criterio:       Dado un test set de M partidos y la Capa 0 implementada,
                cuando se ejecuta el modo de evaluación con configuración
                "Capa 0", entonces el sistema genera un reporte con las 3
                métricas calculadas sobre los M partidos. Dado el mismo test
                set y las Capas 0+1 implementadas, cuando se ejecuta el mismo
                modo con configuración "Capa 0+1", entonces el reporte
                generado usa el mismo test set y es directamente comparable
                con el anterior. Dado que el test set tiene overlap con el
                dataset de entrenamiento, cuando se detecta esto, entonces el
                sistema emite una advertencia visible (no necesariamente
                bloqueante en MVP).
                Validación de calibración (zero-probability): dado el resumen
                agregado de torneo (RF-012) producido durante el backtesting,
                cuando algún equipo participante del torneo tiene P(campeón)
                = 0.0 exacto en las N simulaciones, entonces el reporte
                incluye una advertencia de calibración identificando el equipo
                afectado. Esta condición no interrumpe el backtesting pero
                debe ser visible en el reporte para diagnóstico.
Prioridad:      Must Have
Dependencias:   RF-001 a RF-012 según la configuración de capas a evaluar.
```

---

## 3.2 Web pública (v1.2)

**Contexto:** desde la v1.2 el motor se expone en una web pública, gratuita y de solo
lectura, para que cualquiera pueda "jugar" con las predicciones. La web no agrega modelos:
muestra lo que ya calculan las Capas 0 a 3 y el backtesting (RF-001 a RF-014). Sin cuentas,
sin base de datos, sin apuestas y sin publicidad. Ver [ADR-011](F2_adr/ADR-011-web-fastapi-ssr-snapshots.md).

**Dos modelos, dos fechas:**
- **Modelo actual:** artefactos entrenados con todos los partidos del dataset. Lo usan
  Partido, Ranking y Próximos partidos.
- **Modelo retro:** artefactos con corte 2026-06-11 (el día del partido inaugural del
  Mundial 2026). Lo usan Torneos ("¿lo vio venir?") y el historial de aciertos, para que
  todo lo que se muestre como acierto haya sido predicho sin ver el resultado.

Toda página muestra la fecha "datos hasta" del modelo que usa.

### RF-015: Página "Partido"

```
Descripción:    La web debe permitir elegir dos selecciones (A y B) y la sede
                (`neutral`, `a` si juega de local A, `b` si juega de local B) y
                mostrar P(W), P(D), P(L), los goles esperados de cada una, los
                marcadores más probables, la probabilidad por nivel (0, 0+1,
                0+1+2) y el desglose de Capa 2 por factor.
                "Selección conocida" = tiene rating Elo en el modelo actual.
Actor:          Visitante (navegador)
Precondición:   El modelo actual está cargado.
Postcondición:  Se muestra la predicción con la fecha "datos hasta" del modelo.
Criterio (EARS):
  - CUANDO el visitante elige dos selecciones conocidas distintas y una sede,
    el sistema mostrará P(W)+P(D)+P(L) = 100 % (±0,1 pp) con porcentajes
    redondeados a un decimal, los goles esperados, los 5 marcadores más
    probables (código nuevo sobre la matriz de goles de Capa 1), P(W/D/L)
    de cada nivel y el desglose de Capa 2 (aporte de cada factor en puntos
    porcentuales).
  - El sistema mostrará la predicción con el mismo resultado para la misma
    consulta y el mismo modelo (determinismo, RNF-003).
  - DONDE una selección tenga menos partidos que el umbral del prior Elo
    (ADR-007), el sistema mostrará un aviso de "pocos datos".
Comportamiento no deseado:
  - SI una selección no está en la lista conocida, ENTONCES el sistema responde
    400 con un mensaje en castellano y sin eco del texto recibido.
  - SI las dos selecciones son la misma, ENTONCES el sistema responde 400.
  - SI la sede no es `neutral`, `a` ni `b`, ENTONCES el sistema responde 400.
Prioridad:      Must Have
Dependencias:   RF-002, RF-004, RF-009
```

### RF-016: Página "Ranking"

```
Descripción:    La web debe mostrar el ranking de selecciones por rating Elo,
                con su ataque y defensa de Dixon-Coles y la cantidad de partidos
                que respaldan la estimación.
Actor:          Visitante
Precondición:   El modelo actual está cargado.
Criterio (EARS):
  - CUANDO el visitante abre el ranking, el sistema mostrará todas las
    selecciones ordenadas por Elo descendente, con posición, Elo, ataque,
    defensa, partidos en la ventana de Dixon-Coles y fecha "datos hasta".
  - DONDE una selección no tenga parámetros Dixon-Coles propios o sean de
    baja confianza, el sistema mostrará "estimado desde Elo" en lugar de
    ataque, defensa y partidos.
  - DONDE el visitante filtre por texto (hasta 40 caracteres: letras,
    espacios, guiones, apóstrofos y puntos), el sistema mostrará solo las
    filas cuyo nombre lo contiene, sin JavaScript obligatorio.
Comportamiento no deseado:
  - SI el filtro de texto excede el largo o tiene caracteres no permitidos,
    ENTONCES el sistema responde 400 sin eco del texto recibido.
Prioridad:      Must Have
Dependencias:   RF-001, RF-003
```

### RF-017: Página "Torneos" — retro "¿lo vio venir?" del Mundial 2026

```
Descripción:    La web debe mostrar la simulación Monte Carlo del Mundial 2026
                hecha con el modelo retro (corte 2026-06-11) por nivel (0, 0+1,
                0+1+2), comparada con lo que pasó: campeón real, final real,
                recorrido real de cada selección y métricas de backtest de
                torneo (RF-014).
Actor:          Visitante
Precondición:   El resumen del torneo y la evaluación contra la llave real
                están precalculados al arrancar (RNF-010).
Criterio (EARS):
  - CUANDO el visitante abre la retro, el sistema mostrará por selección la
    probabilidad de clasificar, llegar a cada ronda y salir campeona, y
    marcará la ronda que alcanzó en la realidad.
  - El sistema mostrará la probabilidad y el puesto que el modelo le dio al
    campeón real y a la final real, y la log-loss de campeón contra la
    referencia uniforme.
  - DONDE el visitante elija un nivel, el sistema mostrará los números de ese
    nivel.
  - El sistema mostrará el N de simulaciones y la semilla usados.
Comportamiento no deseado:
  - SI se pide un torneo o nivel que no existe, ENTONCES el sistema responde 404.
Prioridad:      Must Have
Dependencias:   RF-010 a RF-014
```

### RF-018: Página "Próximos partidos" e historial de aciertos

```
Descripción:    La web debe mostrar la predicción del modelo actual para los
                próximos partidos de selecciones conocidos y un historial de
                aciertos ("acertamos X de Y") calculado solo sobre partidos que
                el modelo no vio al entrenarse.
Actor:          Visitante
Precondición:   Existe un fixture de próximos partidos versionado en el repo
                (YAML mantenido a mano hasta que se decida una fuente de datos).
Criterio (EARS):
  - CUANDO el visitante abre la página, el sistema mostrará los próximos
    partidos con P(W/D/L) y el marcador más probable.
  - El sistema mostrará "acertamos X de Y" donde Y son los partidos jugados
    después de la fecha de corte del modelo retro y X los que el resultado más
    probable del modelo retro (nivel 0+1+2) acertó, junto con la log-loss de
    ese conjunto y la de la referencia uniforme. La página aclara que esas
    predicciones son del modelo retro, no del actual.
  - El sistema mostrará los últimos partidos evaluados con la predicción del
    modelo retro y el resultado real.
Comportamiento no deseado:
  - SI un partido del fixture tiene fecha anterior a hoy, ENTONCES el sistema
    no lo muestra entre los próximos.
  - SI el fixture de próximos partidos está vacío o todas sus fechas ya
    pasaron, ENTONCES el sistema muestra "no hay partidos cargados" y el
    historial igual.
  - SI un partido del fixture tiene una selección desconocida, ENTONCES el
    sistema falla al arrancar con un error que nombra el partido (no se omite
    en silencio).
Prioridad:      Should Have
Dependencias:   RF-013, RF-014, RF-015
```

### RF-019: Página "Cómo funciona"

```
Descripción:    La web debe explicar en castellano llano las cuatro capas, cómo
                se validó el modelo y sus límites, con la tabla de backtest por
                nivel (accuracy, Brier, log-loss y referencia uniforme).
Actor:          Visitante
Criterio (EARS):
  - CUANDO el visitante abre la página, el sistema mostrará la tabla de
    backtest de partidos por nivel con el período y la cantidad de partidos.
  - El sistema aclarará que la tabla usa el modelo retro (corte 2026-06-11)
    sobre partidos posteriores al corte, que el modelo no vio.
  - El sistema citará la fuente del dataset (martj42/international_results,
    CC0) y la fecha "datos hasta" de cada modelo.
  - El sistema mostrará el aviso "no es consejo de apuestas" y el enlace al
    código fuente cuando el repo sea público.
Comportamiento no deseado:
  - SI al arrancar no se puede calcular el backtest (falta un artefacto o el
    dataset), ENTONCES la web no arranca y el error nombra lo que falta; no
    se sirve una página con la tabla vacía.
Prioridad:      Must Have
Dependencias:   RF-014
```

---

## 3.3 Clubes argentinos (v1.3)

**Contexto:** el mismo motor (Capas 0 y 1) entrenado aparte con los resultados de la Liga
Profesional argentina (futbol-argentino-data desde la v1.4; antes, football-data.co.uk). La web muestra partidos
destacados cargados a mano en `data/destacados.yaml` y el ranking de clubes. Los partidos
de copa (eliminación directa) muestran cómo se puede definir: 90 minutos, alargue o
penales. Ver [ADR-013](F2_adr/ADR-013-modelo-de-clubes.md).

**Dos modelos, dos fechas (igual que en selecciones):** el modelo de clubes actual
(corte = día siguiente al último partido del dataset de clubes) predice; el modelo de
clubes retro (corte 2026-01-01) mide los aciertos de la temporada 2026 sin haberla visto.

### RF-020: Página "Partido destacado" de clubes, con eliminación 90'/120'/penales

```
Descripción:    La web debe mostrar, para cada partido destacado de
                `data/destacados.yaml`, la predicción del modelo de clubes
                (nivel final 0+1), los goles esperados, los marcadores más
                probables, la probabilidad por nivel, los últimos cruces y,
                si el partido es de eliminación directa, la probabilidad de
                cada desenlace: gana A o B en 90', gana A o B en el alargue,
                o se define por penales, y la de que cada uno pase.
Actor:          Visitante (navegador)
Precondición:   El modelo de clubes actual y el retro están cargados.
Criterio (EARS):
  - CUANDO el visitante abre /clubes/{slug} de un destacado conocido, el
    sistema mostrará P(90') de cada resultado sumando 100 % (±0,1 pp).
  - DONDE el destacado sea de eliminación directa, el sistema mostrará los
    cinco desenlaces sumando 100 % (±0,1 pp) y P(pasa A) + P(pasa B) = 100 %.
  - El alargue se modela con Dixon-Coles sobre 30 minutos (tasas de gol × 1/3)
    y los penales como una moneda (P = 0,5, ADR-009), y la página lo dice.
  - El sistema mostrará la fuente del partido (fecha, hora, sede) y la fecha
    "datos hasta" del modelo de clubes.
  - CUANDO haya un destacado con fecha igual o posterior a "datos hasta", el
    inicio mostrará el próximo en su vitrina.
Comportamiento no deseado:
  - SI un club del destacado no tiene rating en el modelo de clubes, ENTONCES
    la web no arranca y el error nombra el club.
  - SI `data/destacados.yaml` tiene un campo de más, de menos o inválido
    (sede, fecha, fuente no https, slug repetido), ENTONCES la web no arranca
    y el error nombra el campo.
  - SI el corte del modelo retro no es anterior al del actual, ENTONCES la web
    no arranca.
  - SI el slug no existe, ENTONCES el sistema responde 404.
Prioridad:      Should Have
Dependencias:   RF-002, RF-004, RF-011
```

### RF-021: Página "Clubes" con ranking y aciertos de la temporada

```
Descripción:    La web debe mostrar los destacados, el ranking Elo de los clubes
                que jugaron en los últimos 365 días (con goles a favor y en contra
                esperados contra un rival promedio) y los aciertos fuera de
                muestra del modelo de clubes retro en la temporada.
Actor:          Visitante
Criterio (EARS):
  - CUANDO el visitante abre /clubes, el sistema mostrará el ranking solo con
    clubes activos en el último año, ordenado por Elo.
  - El sistema mostrará accuracy y log-loss del modelo retro sobre los partidos
    posteriores a su corte, contra la referencia uniforme.
  - El sistema citará la fuente de los datos de clubes (futbol-argentino-data, ADR-014) y
    aclarará qué competiciones cubre.
Comportamiento no deseado:
  - SI falta el dataset o un artefacto de clubes al arrancar, ENTONCES la web no
    arranca y el error nombra lo que falta.
  - SI el CSV de origen tiene columnas faltantes, nulos, goles
    negativos, fechas ilegibles o partidos duplicados, ENTONCES la importación
    de datos de clubes falla con un error explícito.
Prioridad:      Should Have
Dependencias:   RF-001, RF-003, RF-014
```

---

## 3.4 Pronósticos automáticos (v1.4)

**Contexto:** el sistema pronostica todos los partidos de la Liga Profesional antes de que se
jueguen, carga los resultados y publica el historial completo. Los requisitos EARS, con el
comportamiento no deseado y la validación, están en la
[spec RF-023 a RF-025](specs/RF-023-025-pronosticos-automaticos.md); acá va el resumen.
Fuentes en [ADR-014](F2_adr/ADR-014-fuentes-fixture-y-resultados.md) y automatización en
[ADR-015](F2_adr/ADR-015-registro-inmutable-y-automatizacion.md).

| RF | Qué hace | Prioridad | Depende de |
|----|----------|-----------|------------|
| RF-023 | Publica los pronósticos de cada fecha, con hora y sin cambios posteriores | Should Have | RF-004, RF-021 |
| RF-024 | Carga los resultados y puntúa contra dos referencias simples | Should Have | RF-014, RF-023 |
| RF-025 | Página `/pronosticos` con la próxima fecha y el historial completo | Should Have | RF-023, RF-024 |

---

## 4. Requerimientos No Funcionales (RNF)

### RNF-001 — Eficiencia de rendimiento: simulación Monte Carlo

```
Atributo:     Eficiencia de rendimiento
Descripción:  La simulación Monte Carlo de torneo (RF-010 + RF-011, N=100.000)
              debe completarse en un tiempo acotado en hardware de desarrollo
              estándar (laptop sin GPU), para un torneo de tamaño Mundial
              (48 equipos, fase de grupos + eliminatorias).
Métrica:      ≤ 5 minutos para N=100.000 simulaciones del torneo completo
              (grupos + bracket).
Prioridad:    Must Have
Relacionado:  RF-010, RF-011
```

### RNF-002 — Eficiencia de rendimiento: pipeline completo

```
Atributo:     Eficiencia de rendimiento
Descripción:  El pipeline completo (RF-013) — desde el cálculo/carga de Elo y
              Dixon-Coles hasta el resumen de torneo — debe ejecutarse en un
              tiempo acotado para un fixture de tamaño Mundial.
Métrica:      ≤ 10 minutos end-to-end (incluye la simulación de RNF-001).
Prioridad:    Must Have
Relacionado:  RF-013
```

### RNF-003 — Fiabilidad: reproducibilidad/determinismo

```
Atributo:     Fiabilidad
Descripción:  Dado el mismo dataset de entrada, la misma configuración de
              parámetros y el mismo seed, el sistema debe producir resultados
              idénticos en ejecuciones repetidas.
Métrica:      Probabilidades, deltas y resultados de simulación idénticos
              bit a bit, o dentro de una tolerancia numérica de ±1e-9 para
              cálculos de punto flotante no triviales (ej. estimación MLE de
              Dixon-Coles).
Nota:         El sorteo como criterio de desempate en la selección de mejores
              terceros (RF-010) debe usar el RNG seeded de cada simulación,
              garantizando reproducibilidad incluso en escenarios de empate
              perfecto.
Prioridad:    Must Have
Relacionado:  RF-010, RF-011, RF-014
```

### RNF-004 — Mantenibilidad: cobertura de tests

```
Atributo:     Mantenibilidad
Descripción:  La capa de dominio (Capas 0-3, integración de factores,
              simulación, selección de mejores terceros) debe contar con
              tests unitarios automatizados.
Métrica:      Cobertura de tests ≥ 80% en los módulos de dominio
              (RF-001 a RF-012, incluyendo BestThirdSelector de ADR-004).
Prioridad:    Must Have
Relacionado:  RF-001 a RF-012
```

### RNF-005 — Mantenibilidad: modularidad y configurabilidad

```
Atributo:     Mantenibilidad
Descripción:  Todos los parámetros de modelo (K, ξ, ventanas N/M, umbrales,
              coeficientes de mapeo logit, N de simulaciones, seed, criterios
              de selección de mejores terceros) deben ser modificables vía
              archivo de configuración (YAML/JSON) o variables de entorno,
              sin cambios en código fuente. Cada capa (0-3) y cada factor de
              Capa 2 debe poder habilitarse/deshabilitarse individualmente
              vía configuración.
Métrica:      0 cambios de código fuente requeridos para: (a) modificar
              cualquier parámetro listado en RF-001 a RF-012, (b) ejecutar
              RF-014 con cualquier combinación de capas habilitadas,
              (c) cambiar el orden de criterios de desempate de mejores
              terceros o la cantidad de mejores terceros que clasifican.
Prioridad:    Must Have
Relacionado:  RF-005 a RF-009, RF-010 (mejores terceros), RF-014
```

### RNF-006 — Portabilidad

```
Atributo:     Portabilidad
Descripción:  El sistema debe ejecutarse en cualquier entorno con Python
              3.11+ y las dependencias declaradas, sin pasos de configuración
              manual adicionales.
Métrica:      Instalación completa (clonar repo + instalar dependencias
              declaradas) en ≤ 3 comandos, sin edición manual de archivos de
              configuración para el caso de uso por defecto (con datasets de
              ejemplo incluidos).
Prioridad:    Should Have
Relacionado:  RF-013
```

### RNF-007 — Usabilidad del CLI

```
Atributo:     Usabilidad
Descripción:  Todos los comandos del CLI deben ser auto-documentados.
Métrica:      100% de los comandos soportan --help, mostrando descripción,
              parámetros con sus valores default, y al menos un ejemplo
              de uso.
Prioridad:    Should Have
Relacionado:  RF-013, RF-014
```

### RNF-010 — Eficiencia de rendimiento: web

```
Atributo:     Eficiencia de rendimiento
Descripción:  La web no corre Monte Carlo ni recalibra modelos por request.
              Los resultados de torneo y backtest se precalculan al arrancar;
              por request solo se calcula la predicción de un partido.
Métrica:      p95 ≤ 300 ms por página medido en el servidor sin red, con
              1 vCPU; arranque completo (carga de artefactos + precálculo)
              ≤ 60 s; memoria residente ≤ 512 MB. Son metas: se miden y se
              registran en el PR que construye la web.
Prioridad:    Must Have
Relacionado:  RF-015 a RF-019, RNF-001
```

### RNF-011 — Usabilidad y accesibilidad de la web

```
Atributo:     Usabilidad / accesibilidad
Descripción:  La web es usable desde el celular y sin JavaScript.
Métrica:      Todas las páginas funcionan con JavaScript deshabilitado
              (formularios GET, HTML renderizado en el servidor); diseño
              mobile-first legible a 360 px de ancho; contraste WCAG 2.1 AA;
              textos en castellano rioplatense; probabilidades en porcentaje
              con un decimal.
Prioridad:    Must Have
Relacionado:  RF-015 a RF-019
```

### RNF-012 — Portabilidad y despliegue de la web

```
Atributo:     Portabilidad
Descripción:  La web se empaqueta en una imagen de contenedor que genera los
              artefactos (modelo actual y modelo retro) en el build a partir
              del dataset versionado. En ejecución solo lee el registro
              público de pronósticos, desde una URL fija (v1.4, ADR-015).
Métrica:      `docker build` + `docker run` levantan la web sin pasos
              manuales; `GET /salud` responde 200 cuando los modelos están
              cargados; la imagen corre como usuario no root. Ningún deploy ni
              publicación se hace sin el OK de Giuliano.
Prioridad:    Must Have
Relacionado:  RNF-006
```

## 5. Requerimientos de Seguridad

**Contexto:** el CLI es mono-usuario y sin red. Desde la v1.2 hay además una web pública, anónima y de solo lectura (sin cuentas, cookies ni base de datos), así que la tabla se revisó para un servicio expuesto a internet. Las acciones de la web se formalizan en RNF-013.

| Categoría OWASP | ¿Aplica al MVP? | Justificación / Acción |
|---|---|---|
| A01 — Control de acceso roto | No | Ni el CLI ni la web tienen usuarios, permisos ni datos privados: todo lo que muestra la web es público. Solo se aceptan GET/HEAD (RNF-013). |
| A02 — Fallas criptográficas | No (hoy) | No se manejan credenciales ni datos sensibles en esta versión (sin API keys, ver §6). Requisito anticipado: cuando se incorporen credenciales (F3, football-data.org), deben vivir en variables de entorno, nunca en el repositorio ni en código fuente. |
| A03 — Inyección | **Sí (web)** | Sin base de datos ni ejecución de input. En la web, riesgo de XSS: toda entrada se valida contra listas cerradas y las plantillas usan autoescape. → RNF-013. |
| A04 — Diseño inseguro | Mitigado por diseño | La arquitectura en capas (RF-001 a RF-014) con responsabilidades separadas y parámetros configurables (RNF-005) aísla cada componente y reduce el riesgo de diseño inseguro. |
| A05 — Configuración de seguridad incorrecta | **Sí (web)** | Cabeceras de seguridad (CSP, nosniff, frame-ancestors, HSTS), sin /docs ni stack traces, contenedor no root. → RNF-012, RNF-013. |
| A06 — Componentes vulnerables y desactualizados | **Sí** | Las dependencias Python (numpy, scipy, pandas, etc.) deben auditarse contra CVEs conocidos. → RNF-008. |
| A07 — Fallas de identificación y autenticación | No | No hay autenticación ni en el CLI ni en la web (no hay cuentas). |
| A08 — Fallas de integridad de software y datos | Parcial | Los datasets de entrada (históricos, test set de RF-014) deben validarse estructuralmente antes de procesarse, para que datos corruptos no generen predicciones o métricas inválidas sin aviso. → RNF-009. |
| A09 — Fallas de registro y monitoreo | Parcial (web) | Log de acceso mínimo (método, ruta, código, duración) y `/salud` para el monitoreo del hosting; sin datos personales. → RNF-013. |
| A10 — SSRF | No | La web hace un solo pedido saliente, a la URL fija del registro (v1.4); nunca depende del input del usuario. |

### RNF-008 — Seguridad: auditoría de dependencias

```
Atributo:     Seguridad (OWASP A06)
Descripción:  Las dependencias del proyecto deben auditarse contra
              vulnerabilidades conocidas (CVE) antes de cada entrega
              relevante.
Métrica:      0 vulnerabilidades de severidad HIGH o CRITICAL reportadas por
              pip-audit (o equivalente) sobre el árbol de dependencias
              declarado.
Prioridad:    Should Have
Relacionado:  Restricciones §6
```

### RNF-009 — Fiabilidad/Integridad: validación de datasets de entrada

```
Atributo:     Fiabilidad (OWASP A08)
Descripción:  Antes de procesar un dataset histórico o un test set (RF-001,
              RF-003, RF-014), el sistema debe validar su estructura mínima
              (columnas esperadas, tipos de datos, ausencia de nulos en
              campos clave).
Métrica:      Dado un dataset que no cumple el esquema esperado, el sistema
              rechaza la ejecución con un mensaje de error específico — no
              falla silenciosamente ni produce resultados con datos
              faltantes o incorrectos.
Prioridad:    Must Have
Relacionado:  RF-001, RF-003, RF-014
```

### RNF-013 — Seguridad de la web pública

```
Atributo:     Seguridad (OWASP A03, A04, A05, A06, A09)
Descripción:  La web es pública, anónima y de solo lectura: sin cuentas,
              cookies, formularios que guarden datos ni base de datos.
Métrica:      - Selecciones, sede y nivel se validan contra listas cerradas;
                el filtro de texto del ranking se acota en largo y caracteres
                (RF-016). Un valor inválido da 400/404, nunca 500 ni eco del
                texto recibido. URL de más de 2.048 caracteres: 414.
              - Plantillas con autoescape activo; ningún HTML se arma
                concatenando texto de entrada.
              - Cabeceras en toda respuesta: Content-Security-Policy
                `default-src 'self'; script-src 'none'; style-src 'self';
                img-src 'self' data:; object-src 'none'; base-uri 'none';
                form-action 'self'; frame-ancestors 'none'` (sin estilos
                inline), X-Content-Type-Options: nosniff, Referrer-Policy:
                strict-origin-when-cross-origin, Permissions-Policy mínima y
                HSTS cuando la request llegó por HTTPS (directo o
                `X-Forwarded-Proto: https` de un proxy de confianza).
              - Cache-Control: estáticos con caché larga; páginas con caché
                corta pública (no hay nada privado).
              - Hosts permitidos configurables; un Host fuera de la lista da 400.
              - Solo métodos GET y HEAD; el resto da 405.
              - Límite de tasa por IP en memoria (60 páginas y 300 estáticos
                por minuto por defecto, en cupos separados) que responde 429, con tabla acotada que descarta las
                IPs más viejas; `/salud` queda exento. Detrás de un proxy de
                confianza la IP es la de `X-Real-IP`, que ese proxy debe pisar;
                `X-Forwarded-For` no se usa (ADR-011, enmienda).
              - Errores 400/404/405/429/500 con página genérica, sin stack
                trace ni rutas internas; /docs y /openapi.json deshabilitados.
              - Log de acceso con método, ruta, código y duración; sin IP,
                sin query string y sin cabeceras.
              - pip-audit sin vulnerabilidades conocidas (RNF-008).
Prioridad:    Must Have
Relacionado:  RF-015 a RF-019, RNF-008
```

## 6. Restricciones y supuestos

- Desarrollo y validación con datasets históricos offline (Kaggle/OpenFootball/EloRatings.net); no se requiere API key para el MVP.
- Integración con football-data.org (datos en vivo del Mundial 2026) y creación del repositorio GitHub quedan para F3, no bloquean F1.
- El dataset histórico debe poder dividirse en conjunto de entrenamiento (Elo/Dixon-Coles) y test set temporalmente separado, para que RF-014 sea válido (evitar data leakage).
- La estructura de cada torneo (grupos, brackets, criterios de clasificación, cantidad de mejores terceros, criterios de desempate) se define en formato configurable (JSON/YAML), no hardcodeada — necesario para reutilizar el motor en distintos torneos/ligas a futuro.
- Cuando se incorporen credenciales o API keys (F3, ej. football-data.org), estas se gestionan vía variables de entorno (.env, fuera del control de versiones) desde el primer commit que las introduzca — no es una decisión diferida, surge de RNF-008/A02 (§5).
- El formato del Mundial 2026 (48 equipos, 12 grupos de 4, mejores terceros) es el caso de uso primario del MVP. El sistema debe soportarlo íntegramente, incluyendo el algoritmo de selección de mejores terceros (RF-010, ADR-004).

## 7. Priorización MoSCoW

### Must Have (MVP)

| RF | Nombre | Capa | Prioridad |
|----|--------|------|-----------|
| RF-001 | Cálculo de ratings Elo a partir de resultados históricos | 0 | Must Have |
| RF-002 | Predicción de partido basada en ratings Elo | 0 | Must Have |
| RF-003 | Estimación de parámetros de ataque/defensa por equipo (Dixon-Coles) | 1 | Must Have |
| RF-004 | Predicción W/D/L + scoreline esperado (Dixon-Coles) | 1 | Must Have |
| RF-005 | Factor "forma reciente" | 2 | Must Have |
| RF-006 | Factor "historial H2H" | 2 | Must Have |
| RF-007 | Factor "descanso/fatiga" | 2 | Must Have |
| RF-009 | Integración de factores activos (suma de logits + normalización + desglose) | 2 | Must Have |
| RF-010 | Simulación Monte Carlo — fase de grupos + selección de mejores terceros | 3 | Must Have |
| RF-011 | Simulación Monte Carlo — fase eliminatoria (bracket) | 3 | Must Have |
| RF-012 | Probabilidades agregadas por equipo (avance, semis, campeón) | 3 | Must Have |
| RF-013 | Comando CLI: pipeline completo para un fixture | — | Must Have |
| RF-014 | Modo de evaluación/backtesting por capas (accuracy, Brier, log-loss, zero-prob) | — | Must Have |
| RF-015 | Web: página Partido | web | Must Have |
| RF-016 | Web: página Ranking | web | Must Have |
| RF-017 | Web: retro "¿lo vio venir?" del Mundial 2026 | web | Must Have |
| RF-019 | Web: página Cómo funciona (backtest) | web | Must Have |

### Should Have (post-MVP)

| RF | Nombre | Capa | Prioridad |
|----|--------|------|-----------|
| RF-008 | Factor "valor de plantel / lesiones" (Transfermarkt) | 2 | Should Have |
| RF-018 | Web: próximos partidos e historial de aciertos | web | Should Have (falta decidir la fuente del fixture) |
| RF-020 | Web: partido destacado de clubes (90'/120'/penales) | web | Should Have |
| RF-021 | Web: clubes, ranking y aciertos de la temporada | web | Should Have |
| RF-023 | Pronósticos automáticos por fecha, inmutables | registro | Should Have |
| RF-024 | Carga de resultados y puntaje contra referencias | registro | Should Have |
| RF-025 | Web: historial público de pronósticos | web | Should Have |

### Won't Have — MVP (candidatos a versiones futuras)

| RF | Nombre | Capa | Justificación |
|----|--------|------|---------------|
| RF-W01 | Ajuste Elo por margen de victoria | 0 | Complejiza el modelo; alta varianza en fútbol (gol en contra en el 89' altera marcador sin reflejar desempeño). Impacto medible vía RF-014 post-MVP. |
| RF-W02 | Cuotas de apuestas como factor de Capa 2 | 2 | Requiere integración con fuente de datos en vivo (sin API keys en MVP). Los mercados de apuestas son el mejor agregador de información disponible (lesiones de último momento, clima, etc.) — candidato prioritario para Capa 2 en v2. |
| RF-W03 | Actualización en tiempo real (Bayesian update por resultado) | 3 | Fuera de alcance del CLI offline; requiere infraestructura de streaming. |

---

## Estado del documento (§F1.4)

- ☑ Todos los RF (001-014) tienen criterio de aceptación testeable (Given/When/Then).
- ☑ La priorización MoSCoW está definida y el MVP está claro (todos Must Have salvo RF-008 y RF-W01/02/03).
- ☑ Todos los RNF (001-013) tienen métrica medible, incluyendo los de seguridad (RNF-008, RNF-009, RNF-013).
- ☑ Los requerimientos de seguridad están analizados contra OWASP Top 10 (§5) — formalizados como RNF-008/009; el resto justificado como no aplicable al CLI offline del MVP.
- ☑ El documento tiene número de versión (1.4) y fecha (2026-12-28).
- ☑ Ubicación destino definida: `docs/F1_srs.md`.
- ☑ Formato 48 equipos del Mundial 2026 cubierto en RF-010 (selección de mejores terceros con criterios configurables).
- ☑ Validación zero-probability incorporada en RF-014.
- ☑ Deudas técnicas deliberadas documentadas en Won't Have (margen de victoria, cuotas, tiempo real).

**F1 cerrado (v1.1).** Cambios respecto a v1.0: RF-010 ampliado (mejores terceros + ADR-004),
RF-014 ampliado (zero-probability), Won't Have explícito, RNF-003/005 actualizados.

**v1.2 (2026-12-10):** web pública de solo lectura (RF-015 a RF-019, EARS con
comportamiento no deseado), RNF-010 a RNF-013 y §5 OWASP revisado para un servicio
expuesto. Fuente de datos de próximos partidos pendiente de decisión (RF-018).

**v1.3 (2026-12-11):** clubes argentinos (RF-020 y RF-021, §3.3), con eliminación
90'/120'/penales para partidos de copa. Ver ADR-013.

**v1.4 (2026-12-28):** pronósticos automáticos con historial público (RF-023 a RF-025, §3.4),
aprobados por Giuliano. Ver ADR-014 y ADR-015.
