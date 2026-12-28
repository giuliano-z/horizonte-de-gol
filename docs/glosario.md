# Glosario — Horizonte de Gol

Lenguaje ubicuo del dominio. Los nombres en código siguen estos términos (ADR-002 §6).

| Término | Significado |
|---|---|
| **Selección / Equipo** | Un equipo nacional, identificado por su nombre en el dataset (en inglés: "Argentina", "Spain"). |
| **Partido** | Enfrentamiento entre dos equipos en una fecha, con tipo de sede y, si ya se jugó, goles de cada uno. |
| **Sede** | `local` (el primer equipo juega en su país, recibe ventaja de local), `neutral` o `visitante` (el primero juega en casa del segundo). |
| **G/E/P (W/D/L)** | Gana el local / empate / gana el visitante, siempre desde el equipo listado primero. |
| **Rating Elo** | Número que resume la fuerza de un equipo; se actualiza después de cada partido (RF-001). |
| **d (propensión al empate)** | Parámetro del modelo de Davidson que fija cuánta probabilidad va al empate entre dos equipos parejos (RF-002). |
| **α / β (ataque / defensa)** | Parámetros Dixon-Coles por equipo, en escala logarítmica: goles esperados = exp(μ + α_propio − β_rival + γ·local). α alto = mucho ataque, β alto = buena defensa; las dos tienen media 0 (RF-003, ADR-007). |
| **μ (intercepto)** | Nivel global de goles de Dixon-Coles: log de los goles esperados entre dos equipos promedio en cancha neutral. |
| **γ (ventaja de local)** | Parámetro global Dixon-Coles que suma goles esperados al equipo local. |
| **ρ (correlación de marcadores bajos)** | Parámetro global Dixon-Coles que corrige 0-0, 1-0, 0-1 y 1-1. |
| **ξ (time-decay)** | Peso e^(−ξ·días) que hace que un partido viejo cuente menos en la estimación. |
| **Baja confianza** | Equipo con menos partidos que el mínimo en la ventana; sus α/β salen de una regresión sobre el Elo (ADR-007). |
| **Ventana de estimación** | Partidos con peso e^(−ξ·días) ≥ 0,01 (unos 6,6 años antes de la fecha de corte). |
| **Matriz de goles** | P(goles_local = i, goles_visitante = j) para i, j de 0 a 8 (RF-004). |
| **P_base** | Probabilidad G/E/P de Capa 0 (Elo) o Capa 1 (Dixon-Coles) antes de los factores. |
| **Factor (Capa 2)** | Ajuste circunstancial: forma, H2H, descanso (y plantel, fuera del MVP). |
| **Delta logit (Δ_w, Δ_l)** | Lo que un factor suma a log(P(G)/P(E)) y log(P(P)/P(E)). |
| **P_final** | Probabilidad G/E/P después de integrar los factores activos (RF-009). |
| **Contexto de predicción** | El partido más el historial previo a su fecha que necesitan los factores. |
| **Artefactos** | Resultados del entrenamiento persistidos en JSON: ratings y d, parámetros Dixon-Coles, coeficientes de Capa 2. |
| **Fecha de corte** | Último día (excluido) de los datos de entrenamiento. Todo lo posterior es test. |
| **Torneo** | Definición configurable (YAML): grupos, fixture, criterios de clasificación y llaves. |
| **Mejores terceros** | Terceros de grupo que avanzan por ranking entre grupos (Mundial 2026: 8 de 12). |
| **Llave / Bracket** | Estructura de cruces eliminatorios por ronda. |
| **Origen de cruce** | De dónde sale cada lado de un cruce: `1A` (primero del grupo A), `2B`, `3ABCDF` (tercero de alguno de esos grupos) o `W74` (ganador del cruce 74). |
| **Cupo de tercero** | Lugar de la llave reservado a un mejor tercero de ciertos grupos; la asignación por combinación está en ADR-009. |
| **P(elimina)** | Probabilidad de pasar un cruce: gana en 90 minutos, o empata y gana el alargue o los penales. |
| **Simulación** | Una realización completa del torneo con resultados sorteados; el Monte Carlo repite N veces. |
| **Referencia uniforme** | Predecir 1/3 a cada resultado (log-loss ln 3 ≈ 1,099): lo mínimo que un modelo tiene que superar. |
| **Fuga de datos** | Que un artefacto haya visto datos del período que se evalúa; el backtest lo avisa. |
| **Backtest** | Evaluar predicciones contra resultados reales de un período posterior a la fecha de corte. |
| **Brier / Log-loss / Accuracy** | Métricas de calidad probabilística: error cuadrático, penalización logarítmica y tasa de acierto del resultado más probable. |
| **Modelo actual** | Artefactos entrenados con todo el dataset; lo usa la web para Partido y Ranking. |
| **Modelo retro** | Artefactos con corte 2026-06-11 (inicio del Mundial 2026); lo usan la retro y el historial de aciertos, para que todo acierto mostrado sea fuera de muestra. |
| **Snapshot de la web** | Todo lo que muestra la web, calculado al arrancar e inmutable (ADR-011). |
| **Selección activa** | La que jugó en los últimos 4 años; las únicas que aparecen en el ranking y los selectores. |
| **Modelo de clubes** | El mismo motor entrenado con la Liga Profesional argentina (ADR-013); su retro tiene corte 2026-01-01. |
| **Partido destacado** | Partido de clubes cargado a mano en `data/destacados.yaml`, con la fuente del dato; tiene página propia. |
| **Desenlace de eliminación** | Gana A o B en 90', gana A o B en el alargue, o penales; los cinco suman 100 %. |
| **Club activo** | El que jugó en los últimos 365 días; los únicos del ranking de clubes. |
| **Tanda** | Partidos cuyos pronósticos se publican juntos: una fecha del torneo o una ronda de playoffs (`data/pronosticos/`). |
| **Cruce** | Local y visitante de un partido del calendario, todavía sin resultado. |
| **Registro** | Rama `registro` del repo: un archivo por tanda, que no se modifica, más los resultados y el puntaje (ADR-015). |
| **Referencia histórica** | Dar siempre las frecuencias de local, empate y visitante de 2021-2025; es contra lo que se compara el modelo de clubes. |
| **Fuera de término** | Pronóstico publicado después del inicio del partido; se muestra y no puntúa. |
