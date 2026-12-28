# ADR-014 — Fuentes: fixture oficial de AFA versionado y resultados de football-data.co.uk

*Fecha: 2026-12-28 · Estado: **propuesto** · Decide: Giuliano*
*Relacionado: [spec](../specs/RF-023-025-pronosticos-automaticos.md) · [ADR-005](ADR-005-dataset-historico-offline.md) · [ADR-013](ADR-013-modelo-de-clubes.md) · [ADR-015](ADR-015-registro-inmutable-y-automatizacion.md)*

## Contexto
Los pronósticos automáticos necesitan saber qué partidos vienen y cómo terminaron. La fuente tiene
que cubrir la temporada actual de la liga argentina, ser gratis y permitir este uso.

## Opciones (verificadas el 2026-12-28)
| Fuente | Liga argentina actual | Clave | Límites y condiciones |
|---|---|---|---|
| [football-data.co.uk](https://www.football-data.co.uk/data.php) | Sí: 509 partidos de 2026, hasta la final del 12/12 | No | Actualiza dos veces por semana. Gratis "for private individuals only", no para productos comerciales o de entrenamiento de datos con bots |
| [API-Football](https://www.api-football.com/pricing), gratis | No: 2026 responde "[try from 2022 to 2024](https://github.com/MatrixLabSports/MATRIX-LAB/issues/3)" (reporte de un tercero) | Sí | 100 pedidos por día; el plan pago más barato figura a US$ 16 por mes |
| [football-data.org](https://www.football-data.org/coverage), gratis | No está entre sus 12 competiciones | Sí | Trae Champions y Brasileirão |
| [TheSportsDB](https://www.thesportsdb.com/docs_api_guide), gratis | Parcial | Clave pública | 15 eventos por temporada y 1 próximo por liga: no alcanza |
| [openfootball](https://github.com/openfootball/south-america) (CC0) | 2025 sí; 2026 no se encontró | No | La mejor licencia, sin garantía de estar al día |

Las APIs se compararon por su documentación, sin probarlas: la red de desarrollo no llega a ellas.

## Decisión
- **Fixture:** el [oficial de AFA](https://www.afa.com.ar/es/posts/sorteo-de-la-liga-profesional-2027), en
  un YAML del repo. Ya están las 30 fechas de 2027 (15 por torneo). No hace falta la hora de cada
  partido: se publica tres días antes y al puntuar se compara con la hora real de la fuente.
- **Playoffs:** se agregan por PR cuando se conocen los cruces.
- **Resultados:** `new/ARG.csv` de football-data.co.uk, la fuente que ya usa el modelo. Se guardan solo
  resultados, sin cuotas y con la fuente citada. Pocas descargas, y solo si el archivo cambió.
- **Sin clave ni cuenta nueva.**

## Riesgo: condiciones de uso
El proyecto es personal y sin fines comerciales, pero la frase sobre bots y entrenamiento de datos es
ambigua para un modelo público que descarga solo. El `robots.txt` bloquea rastreadores de IA y no al
resto. **Giuliano le escribe al autor antes del estreno.** Si dice que no, se deja de descargar y los
15 resultados por fecha se cargan por PR desde otra fuente; el resto del diseño no cambia.
La duda alcanza también al dataset de clubes que ya está en el repo (ADR-013): se pregunta por ambos.

## Alternativas descartadas
- **API-Football paga:** gasto mensual para algo que se resuelve gratis.
- **Leer ESPN u otros sitios sin API pública:** sin permiso explícito y frágil.
- **Cargar todo a mano:** es lo que se quiere dejar atrás; queda como plan B.

## Consecuencias
- Los resultados pueden tardar unos días y no hay datos en vivo.
- Libertadores y Champions van a necesitar otra fuente.
- Reprogramaciones: no hay que tocar el fixture, porque el partido se identifica por torneo y pareja.

## Señal de cambio
Que el autor no dé permiso, que falten resultados en dos fechas seguidas o que se sumen otras copas.
