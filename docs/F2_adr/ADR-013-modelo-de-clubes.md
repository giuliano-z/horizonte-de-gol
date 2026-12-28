# ADR-013 — Modelo de clubes: mismo motor, datos y config aparte, nivel final 0+1

*Fecha: 2026-12-11 · Estado: aceptado · Decide: Claude (modo autónomo); Giuliano pidió clubes y probabilidades de 90'/120'/penales*
*Relacionado: [estado](../estado.md) · [SRS v1.3 §3.3](../F1_srs.md) · [spec](../specs/RF-020-021-clubes.md) · [ADR-007](ADR-007-dixon-coles-map-ventana-prior-elo.md) · [ADR-009](ADR-009-montecarlo-vectorizado-llave-terceros.md) · [ADR-011](ADR-011-web-fastapi-ssr-snapshots.md)*

## Contexto
Giuliano pidió fútbol de clubes (Liga Argentina primero, Champions después) y, para partidos
de copa, la probabilidad de definirse en 90 minutos, en el alargue o por penales. El primer
caso es la final del Clausura 2026, River Plate vs Rosario Central (sábado 12/12, cancha
neutral, alargue y penales). El motor no sabe nada de selecciones: recibe partidos con el
esquema de martj42 (fecha, local, visitante, goles, torneo, neutral) y devuelve probabilidades.

## Decisión
- **Mismo motor, entrenado aparte.** Los clubes tienen su propio dataset
  (`data/raw/clubes/argentina.csv`), su config (`config/clubes.yaml`) y sus artefactos
  (`data/artifacts/clubes` y `clubes_retro`). No se mezclan con selecciones.
- **Fuente: football-data.co.uk** (`new/ARG.csv`, Liga Profesional y Copa de la Liga desde
  2012). El sitio no publica una licencia, solo un descargo de responsabilidad. Se versionan
  únicamente los resultados (hechos), con atribución en la web y en `data/README.md`; las
  cuotas de apuestas se descartan al importar. La hora del CSV es la del Reino Unido y se
  convierte a la fecha local (`America/Argentina/Buenos_Aires`).
- **Config validada en 2025, evaluada en 2026.** Con corte 2025-01-01 y test en 2025 se
  eligieron K=16 y ventaja local 60 (log-loss Capa 0: 1,088 contra 1,099 uniforme; K=32/V=100
  daba peor). Recién después se midió 2026 con corte 2026-01-01: Capa 0 1,075, Capa 0+1 1,056,
  Capa 0+1+2 1,058 (508 partidos).
- **Nivel final 0+1 para clubes.** La Capa 2 (forma, H2H, descanso) no mejoró fuera de muestra
  ni en 2025 ni en 2026, así que la web usa Elo + Dixon-Coles y muestra la Capa 2 solo como
  referencia en la tabla por nivel. Transparencia: este nivel se eligió viendo también 2026
  (0+1 1,056 contra 0+1+2 1,058, diferencia mínima). Los parámetros sí son fuera de muestra;
  la elección del nivel, no del todo.
- **Eliminación directa en el dominio** (`capa3_montecarlo/eliminacion.py`): P(90') de Capa 1;
  el alargue es Dixon-Coles sobre 30 minutos (tasas × 1/3); los penales, una moneda (0,5,
  como en ADR-009). El Monte Carlo usa la misma función para P(elimina), así que la página y la
  simulación no pueden divergir.
- **Partidos destacados cargados a mano** en `data/destacados.yaml`, con esquema estricto y
  la URL de la fuente del dato (fecha, hora, sede). Es un puente hasta tener la API del fixture
  (RF-018).

## Alternativas descartadas
- **Un modelo único clubes + selecciones:** no comparten rivales; los ratings no son
  comparables y el prior Elo de uno contaminaría al otro.
- **Copiar los K y ventaja de selecciones:** en 2025 daban peor log-loss que K=16/V=60.
- **Elegir la config mirando 2026:** sería sobreajustar al período que la web muestra como
  fuera de muestra.
- **Penales con historial por club:** no hay datos de tandas por club en la fuente; un
  coeficiente con pocas tandas sería ruido presentado como señal.
- **Cargar el dataset desde la web al arrancar:** la imagen no descarga nada (ADR-011).

## Consecuencias
- La liga argentina es muy pareja: el modelo acierta ~45 % (azar 33 %). La página lo dice.
- Champions u otras ligas se suman con otro CSV de la misma fuente y otro modelo, sin tocar el
  dominio.
- Los destacados vencidos quedan en la página hasta que se registre su resultado (pendiente).

## Enmienda (2026-12-28): fuente de datos
[ADR-014](ADR-014-fuentes-fixture-y-resultados.md) reemplaza football-data.co.uk por futbol-argentino-data, que tiene
licencia abierta. Vuelto a medir con esa fuente (cada año, con corte el 1 de enero; log-loss, más bajo es mejor):

| Año | Partidos | Capa 0 | Capa 0+1 | Capa 0+1+2 |
|---|---|---|---|---|
| 2023 | 582 | 1,070 | 1,072 | 1,073 |
| 2024 | 581 | 1,063 | 1,061 | 1,060 |
| 2025 | 510 | 1,089 | 1,083 | 1,081 |
| 2026 | 510 | 1,053 | 1,055 | 1,053 |

**Los tres niveles rinden casi igual** y ninguno gana todos los años, así que ya no vale decir que la Capa 2 "no
mejora": mejora o empeora en la tercera cifra. Se mantiene 0+1 porque es el nivel más simple que además estima goles
(el Elo solo no los da), y porque cambiarlo mirando 2026 sería sobreajustar.

## Señal de cambio
Revisar si la Capa 2 empieza a mejorar el log-loss de clubes en una temporada nueva, si
aparece una fuente con licencia explícita o con copas (Libertadores, Copa Argentina), o si
se consigue un historial de penales que mejore la moneda en un backtest.
