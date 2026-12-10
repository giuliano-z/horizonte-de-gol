# ADR-007 — Dixon-Coles: parametrización log, MAP con prior débil, ventana por peso y prior Elo

*Fecha: 2026-12-10 · Estado: aceptado · Decide: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [ADR-003](ADR-003-stack-computo-config-cli-persistencia.md) · [ADR-006](ADR-006-dominio-sin-io-y-artefactos.md) · [spec RF-003/004](../specs/RF-003-004-dixon-coles.md)*

## Contexto
El SRS (RF-003) pide α/β por equipo, ρ y γ globales, MLE con time-decay ξ = 0,0019 y el Elo
como prior para equipos con menos de 5 partidos. Deja abiertos cuatro puntos que cambian los
números:
1. Cómo se parametriza (multiplicativo o en log, y cómo se fija la escala).
2. Qué pasa con equipos que ganan o empatan sin recibir goles: la MLE pura lleva su defensa a
   infinito. Con selecciones chicas y pocos partidos pasa seguido.
3. Qué partidos entran: el dataset arranca en 1872 y con ξ = 0,0019 un partido de hace 20 años
   pesa 10⁻⁶. Meterlos no aporta y sí suma equipos que ya no existen.
4. Cómo se usa el Elo como "prior" para los equipos con pocos datos.

## Decisión
- **Parametrización en log:** log λ_local = μ + α_local − β_visitante + γ·h_local, y simétrico
  para el visitante. α alto = mucho ataque, β alto = buena defensa. μ es el nivel global de
  goles. La escala se fija con media(α) = media(β) = 0 sobre los equipos estimados, centrando
  después del ajuste (la verosimilitud no cambia; μ absorbe el corrimiento).
- **MAP con prior N(0, σ²) sobre α y β** (`sigma_prior = 1`). Es débil: un equipo con 30
  partidos efectivos se encoge alrededor de un 4 %. A cambio, ningún parámetro diverge.
- **Ventana por peso:** entran los partidos con e^(−ξ·t) ≥ `peso_minimo_partido` (0,01, unos
  6,6 años). El conteo de "menos de 5 partidos" del SRS se hace dentro de esa ventana, y solo
  contra rivales también estimables (se itera hasta que el conjunto no cambia).
- **Prior Elo = regresión:** con los equipos estimados se ajusta por mínimos cuadrados sin
  ponderar α ≈ a₀ + a₁·z y
  β ≈ b₀ + b₁·z, con z = (Elo − rating_inicial)/400. Los equipos con pocos datos (y los que
  solo tienen Elo) toman α/β de esa recta y quedan `baja_confianza`. La misma recta en z = 0 da
  los parámetros `por_defecto` para equipos desconocidos.
- **Optimización:** L-BFGS-B con gradiente analítico (incluida la derivada de τ), ρ acotado a
  ±0,5. τ ≤ 0 se recorta a 10⁻¹⁰ en la verosimilitud y a 0 en la matriz. Si no converge o ρ queda
  en la cota: `RuntimeError`.
- **Elo del prior:** la CLI recalcula el Elo hasta la fecha de corte en vez de leer
  `ratings.json`, para que el prior nunca use un Elo con otra fecha (fuga de datos).
- **Matriz 9×9 renormalizada** (RF-004): la masa de más de 8 goles se reparte proporcionalmente.
  Solo pesa en goleadas, donde P(G) ya es casi 1.

## Alternativas consideradas
- **MLE pura con cotas sobre α/β:** las cotas son arbitrarias y el equipo queda pegado a ellas;
  el prior es la versión con fundamento de lo mismo.
- **Prior jerárquico centrado en el Elo para todos los equipos:** más elegante, pero mezcla las
  capas (la Capa 1 dejaría de ser comparable contra la 0 en el backtest) y es más trabajo.
- **Usar todo el histórico:** 50 mil partidos y equipos como Yugoslavia en el ajuste, para
  cambiar los resultados en la cuarta cifra.

## Consecuencias
- Con el dataset real: 6.172 partidos, 217 equipos estimados, 0,2 s de ajuste.
- Fuera de muestra (649 partidos después del 2026-06-11) la Capa 1 mejora log-loss y Brier
  sobre la Capa 0 (0,861 contra 0,871; 0,504 contra 0,511).
- `ArtefactosModelo` tiene `capa1: ParametrosCapa1 | None`, obligatorio como argumento.

## Señal de cambio
Si el backtest de RF-014 muestra que los equipos de baja confianza empeoran mucho el log-loss,
o que selecciones con pocos partidos por año quedan mal estimadas, revisar
`peso_minimo_partido` y `sigma_prior` (o pasar al prior jerárquico).
