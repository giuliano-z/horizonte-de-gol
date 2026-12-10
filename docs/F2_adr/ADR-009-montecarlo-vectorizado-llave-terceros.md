# ADR-009 — Monte Carlo vectorizado, llave en YAML y asignación de terceros

*Fecha: 2026-12-10 · Estado: aceptado · Decide: Claude (modo autónomo)*
*Relacionado: [estado](../estado.md) · [ADR-004](ADR-004-seleccion-mejores-terceros.md) (lo enmienda) · [ADR-007](ADR-007-dixon-coles-map-ventana-prior-elo.md) · [ADR-008](ADR-008-capa2-coeficientes-calibrados.md) · [spec RF-010..012](../specs/RF-010-012-montecarlo.md)*

## Contexto
El SRS pide 100.000 simulaciones de un torneo configurable, con mejores terceros (ADR-004),
reproducibles y en menos de 5 minutos. Quedaban sin definir el formato del torneo, cómo se
sortea un partido, cómo se resuelve un cruce que termina empatado y cómo se ubica a cada
tercero en la llave. Para el Mundial 2026, la FIFA ubica a los terceros con una tabla de 495
filas (Anexo C del reglamento) que no se pudo descargar desde este entorno.

## Decisión
- **Torneo en YAML:** grupos, partidos con sede, criterios de grupo y de terceros, y la llave
  como lista de cruces con orígenes `1A`, `2B`, `3ABCDF` (tercero de esos grupos) o `W74`
  (ganador del cruce 74), y `pais_sede` opcional. Pydantic valida el esquema en
  infraestructura; `DefinicionTorneo` valida la coherencia en el dominio.
- **Vectorizado sobre las N simulaciones:** cada partido se sortea para las N a la vez; las
  tablas son arrays (N, equipos). Antes de simular se precalcula el sorteo de cada partido de
  grupo y P(eliminar) para todo par de equipos (neutral y con anfitrión local). El Mundial
  2026 completo corre 100.000 veces en ~1,5 s.
- **Una sola implementación de los desempates:** `ordenar_por_criterios` (np.lexsort por
  criterio, con `sorteo` del generador de la simulación). La usa el simulador con N filas y
  `ClassificationEngine` con una. **Enmienda a ADR-004:** el simulador no recibe el engine
  por inyección ni arma `PosicionGrupo` por simulación (serían ~5 millones de objetos); los
  dos comparten la misma función, que es lo que ADR-004 quería proteger.
- **Partido de grupo en dos pasos:** G/E/P con la predicción final del pipeline (respeta las
  capas activas) y el marcador con la matriz Dixon-Coles condicionada a ese resultado (da la
  diferencia de gol). Por eso Dixon-Coles es obligatorio aun en nivel 0.
- **Cruce eliminatorio:** P(elimina) = P(G) + P(E) · (P(G alargue) + P(E alargue) / 2). El
  alargue es Dixon-Coles con las tasas a 1/3 (30 de 90 minutos); los penales, una moneda.
- **Foto al inicio del torneo:** todos los partidos se evalúan con el historial cortado en
  `fecha_inicio`. La forma no se actualiza con resultados simulados.
- **Terceros:** cada combinación de 8 grupos se ubica en los cupos con un backtracking
  determinista (cupos en el orden de la llave, grupos en orden alfabético). Se verificó que
  las 495 combinaciones del Mundial 2026 tienen lugar. No es la tabla de la FIFA: para la
  combinación real de 2026 (B, D, E, F, I, J, K, L) la FIFA hizo 1E–3D y esta regla hace 1E–3B.
- **Desempates sin datos:** el Mundial usa enfrentamiento directo y fair play antes del
  sorteo. Sin tarjetas en el dataset, el YAML usa puntos, diferencia de gol, goles a favor y
  sorteo. Pedir `tarjetas` en una simulación falla en vez de inventar el dato.

## Alternativas
- **Bucle por simulación con objetos (ADR-004 al pie de la letra):** claro pero ~100 veces
  más lento. Descartada por el presupuesto de tiempo y porque la web va a querer correrlo.
- **Muestrear el marcador directo de Dixon-Coles:** ignora las capas 0 y 2. Descartada.
- **Penales por Elo:** la evidencia sobre penales es cercana a 50/50. Se deja la moneda.
- **Tabla del Anexo C cargada a mano:** es lo correcto; queda pendiente de conseguir la tabla.

## Consecuencias
- (+) Cualquier formato de grupos + llave se describe en YAML sin tocar código.
- (+) Reproducible: un único generador desde el seed recorre todas las fases en orden fijo.
- (−) En combinaciones de terceros distintas de la real, el cruce puede no ser el oficial.
  Cambia a quién enfrenta cada primero en dieciseisavos, no quién clasifica.
- (−) Sin desempate por enfrentamiento directo, empates en puntos entre tres equipos pueden
  resolverse distinto que en el reglamento.

## Señal de cambio
- Conseguir el Anexo C (PDF del reglamento o acceso a una fuente con la tabla): cargarlo como
  `asignacion_terceros` en el YAML y usar el backtracking solo como respaldo.
- Un dataset con tarjetas o la necesidad de simular torneos en curso.
