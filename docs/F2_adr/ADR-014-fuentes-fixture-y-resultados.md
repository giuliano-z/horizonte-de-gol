# ADR-014 — Fuentes: fixture oficial de AFA versionado y resultados de futbol-argentino-data

*Fecha: 2026-12-28 · Estado: aceptado · Decide: Giuliano (OK del 2026-12-28)*
*Relacionado: [spec](../specs/RF-023-025-pronosticos-automaticos.md) · [ADR-005](ADR-005-dataset-historico-offline.md) · [ADR-013](ADR-013-modelo-de-clubes.md) · [ADR-015](ADR-015-registro-inmutable-y-automatizacion.md)*

## Contexto
Los pronósticos automáticos necesitan saber qué partidos vienen y cómo terminaron. La fuente tiene
que cubrir la temporada actual de la liga argentina, ser gratis y permitir este uso.

## Opciones (verificadas el 2026-12-28)
| Fuente | Liga argentina actual | Clave | Límites y condiciones |
|---|---|---|---|
| [futbol-argentino-data](https://github.com/rhinoah/futbol-argentino-data) | Sí: 510 partidos de 2026, hasta la final del 12/12 | No | Se actualiza todos los días. Datos CC BY-SA 4.0: permite usar, modificar y republicar citando la fuente y con la misma licencia |
| [football-data.co.uk](https://www.football-data.co.uk/data.php) | Sí: 509 partidos de 2026, hasta la final del 12/12 | No | Actualiza dos veces por semana. Gratis "for private individuals only", no para productos comerciales o de entrenamiento de datos con bots |
| [API-Football](https://www.api-football.com/pricing), gratis | No: 2026 responde "[try from 2022 to 2024](https://github.com/MatrixLabSports/MATRIX-LAB/issues/3)" (reporte de un tercero) | Sí | 100 pedidos por día; el plan pago más barato figura a US$ 16 por mes |
| [football-data.org](https://www.football-data.org/coverage), gratis | No está entre sus 12 competiciones | Sí | Trae Champions y Brasileirão |
| [TheSportsDB](https://www.thesportsdb.com/docs_api_guide), gratis | Parcial | Clave pública | 15 eventos por temporada y 1 próximo por liga: no alcanza |
| [openfootball](https://github.com/openfootball/south-america) (CC0) | 2025 sí; 2026 no se encontró | No | La mejor licencia, sin garantía de estar al día |

Los dos primeros se descargaron y se midieron. Las APIs se compararon por su documentación, sin probarlas: la red de desarrollo no llega a ellas.

## Decisión
- **Fixture:** el [oficial de AFA](https://www.afa.com.ar/es/posts/sorteo-de-la-liga-profesional-2027), en
  un YAML del repo. Ya están las 30 fechas de 2027 (15 por torneo). No hace falta la hora de cada
  partido: se publica tres días antes y al puntuar se compara con la hora real de la fuente.
- **Playoffs:** se agregan por PR cuando se conocen los cruces.
- **Resultados:** [futbol-argentino-data](https://github.com/rhinoah/futbol-argentino-data), armado desde Wikipedia en
  español. Giuliano pidió no depender del permiso de nadie: esta licencia ya lo da por escrito.
- **Reemplaza a football-data.co.uk en todo el modelo de clubes**, no solo en los pronósticos. El dataset de clubes
  del repo pasa a CC BY-SA 4.0, con la atribución en `data/README.md` y en la web. El código sigue siendo MIT.
- **Sin clave ni cuenta nueva.**

## Comparación con la fuente actual
- Desde 2019, 3.784 de 3.811 partidos aparecen en las dos con hasta 3 días de diferencia; 3.774 tienen el mismo
  marcador. Los 10 distintos son de eliminación directa: en 8 la fuente nueva suma goles del alargue y en 2 las
  fuentes se contradicen. Los 27 restantes no se revisaron uno por uno.
- En 2026 el modelo rinde igual: log-loss 1,039 contra 1,041 con la fuente actual.
- Agrega la hora local, la cancha neutral y si un partido se suspendió o se definió por escritorio.

## Riesgos
- **Lo mantiene una sola persona** y todavía no tiene cargados los torneos de 2027. **Plan B:** el código que lee
  Wikipedia es MIT, así que se puede correr sobre las páginas de 2027 desde nuestra automatización. Plan C: cargar
  los 15 resultados por PR.
- **Wikipedia la edita cualquiera.** El dataset se valida contra la tabla de posiciones; además, un marcador
  corregido recalcula el puntaje y deja rastro (N7).
- **Algunas filas suman otras fuentes** con condiciones propias. En Primera, desde 2012, es 1 de 6.665: al
  importar se toman solo las que salen de Wikipedia y se informa cuántas quedan afuera.
- El CSV viejo queda en el historial de git; desde el cambio se deja de usar y de descargar.

## Alternativas descartadas
- **Seguir con football-data.co.uk:** su aviso sobre bots y entrenamiento de datos es ambiguo para este uso y
  obligaría a pedir permiso.
- **API-Football paga:** gasto mensual para algo que se resuelve gratis.
- **Leer ESPN u otros sitios sin API pública:** sin permiso explícito y frágil.
- **Cargar todo a mano:** es lo que se quiere dejar atrás; queda como plan C.

## Consecuencias
- Los resultados pueden tardar unos días y no hay datos en vivo.
- Libertadores y Champions van a necesitar otra fuente.
- Reprogramaciones: no hay que tocar el fixture, porque el partido se identifica por torneo y pareja.

## Señal de cambio
Que el dataset se abandone o cambie de licencia, que falten resultados en dos fechas seguidas o que se sumen otras copas.
