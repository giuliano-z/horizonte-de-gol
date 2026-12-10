# ADR-008 — Capa 2: factores antisimétricos con coeficientes calibrados fuera de muestra

*Fecha: 2026-12-10 · Estado: aceptado · Decide: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [ADR-002](ADR-002-patron-capas-factores-pipeline.md) · [ADR-006](ADR-006-dominio-sin-io-y-artefactos.md) · [ADR-007](ADR-007-dixon-coles-map-ventana-prior-elo.md) · [spec RF-005..009](../specs/RF-005-009-capa2-factores.md)*

## Contexto
El SRS define qué mide cada factor y dice que el "coeficiente de mapeo" a logit es
configurable, pero no de dónde sale el número. Un coeficiente elegido a mano es una opinión
disfrazada de modelo: puede hacer que la Capa 2 empeore la predicción sin que nadie lo note.
Además, la regla de descanso del SRS (diferencia de días con techo en 7) aplicada tal cual a
selecciones da ventaja máxima a un equipo que descansó 120 días contra uno que descansó 30,
algo que no es fatiga.

## Decisión
- **Factores antisimétricos con un coeficiente:** cada factor da un valor x (cambiar local por
  visitante le cambia el signo) y aporta delta_w = c·x, delta_l = −c·x. Un parámetro por factor.
- **Coeficientes calibrados fuera de muestra:** con los partidos de los 730 días previos a la
  fecha de corte, cada uno predicho por una Capa 1 estimada solo con datos anteriores a su
  bloque de 90 días (re-estimar es barato: 0,2 s), se minimiza el log-loss de la predicción
  integrada (L-BFGS-B, gradiente analítico, |c| ≤ 3). El artefacto `capa2.json` guarda c y el
  log-loss antes y después.
- **Override en la config:** `capa2_factores.coeficientes` pisa el valor calibrado. Sin ninguno
  de los dos, el builder falla (no hay default).
- **Descanso:** cada equipo cuenta como máximo 10 días de descanso (`tope_descanso_dias`) antes
  de restar; la diferencia tiene techo en 7. Cumple los tres criterios del SRS (6 contra 2 da 4;
  iguales da 0; más de 7 de diferencia da 7) y deja en 0 los casos de meses sin jugar.
- **Registry de fábricas:** el registry guarda `(ConfiguracionCapa2, coeficiente) -> factor`;
  el builder le pasa el coeficiente. Los factores siguen sin I/O.
- **HistorialPartidos:** índice por equipo y por cruce, con búsqueda binaria por fecha, para
  que los factores vean solo el pasado del partido.

## Alternativas consideradas
- **Coeficientes fijos a mano en el YAML:** más simple, pero no se puede saber si la Capa 2
  ayuda o molesta. Queda disponible como override.
- **Calibrar con la base estimada en la fecha de corte:** la base ya "vio" los partidos de la
  ventana y los factores quedarían en ~0 por construcción. Por eso la base se re-estima por bloque.
- **Delta_w y delta_l con coeficientes independientes:** el doble de parámetros para un efecto
  que, por simetría, debería ser el mismo.

## Consecuencias
- Con el dataset real, forma y descanso quedan en ~0 (Dixon-Coles con time-decay ya captura lo
  reciente) y el H2H en 0,33. El desglose lo muestra y es un resultado contable para el portfolio.
- Calibrar tarda unos 4 s (9 re-estimaciones de Elo y Dixon-Coles).

## Señal de cambio
Si el backtest de RF-014 muestra que la Capa 2 empeora el log-loss fuera de muestra, o si se
agrega RF-008 con datos reales, recalibrar y revisar si un coeficiente por factor alcanza.
