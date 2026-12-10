# Glosario — Horizonte de Gol

Lenguaje ubicuo del dominio. Los nombres en código siguen estos términos (ADR-002 §6).

| Término | Significado |
|---|---|
| **Selección / Equipo** | Un equipo nacional, identificado por su nombre en el dataset (en inglés: "Argentina", "Spain"). |
| **Partido** | Enfrentamiento entre dos equipos en una fecha, con tipo de sede y, si ya se jugó, goles de cada uno. |
| **Sede** | `local` (el primer equipo juega en su país, recibe ventaja de local) o `neutral`. |
| **G/E/P (W/D/L)** | Gana el local / empate / gana el visitante, siempre desde el equipo listado primero. |
| **Rating Elo** | Número que resume la fuerza de un equipo; se actualiza después de cada partido (RF-001). |
| **d (propensión al empate)** | Parámetro del modelo de Davidson que fija cuánta probabilidad va al empate entre dos equipos parejos (RF-002). |
| **α / β (ataque / defensa)** | Parámetros Dixon-Coles por equipo, en escala logarítmica: goles esperados = exp(α_propio + β_rival + γ·local) (RF-003). |
| **γ (ventaja de local)** | Parámetro global Dixon-Coles que suma goles esperados al equipo local. |
| **ρ (correlación de marcadores bajos)** | Parámetro global Dixon-Coles que corrige 0-0, 1-0, 0-1 y 1-1. |
| **ξ (time-decay)** | Peso e^(−ξ·días) que hace que un partido viejo cuente menos en la estimación. |
| **Baja confianza** | Equipo con menos partidos que el mínimo; sus α/β salen del Elo como prior. |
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
| **Simulación** | Una realización completa del torneo con resultados sorteados; el Monte Carlo repite N veces. |
| **Backtest** | Evaluar predicciones contra resultados reales de un período posterior a la fecha de corte. |
| **Brier / Log-loss / Accuracy** | Métricas de calidad probabilística: error cuadrático, penalización logarítmica y tasa de acierto del resultado más probable. |
