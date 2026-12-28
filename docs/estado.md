---
proyecto: Horizonte de Gol
tipo: motor de prediccion de futbol de selecciones (libreria + CLI + web publica)
estado: activo
fase: F3 · Construcción (GZSM 2.0, módulo Construir) · modo autónomo
ultimo_update: 2026-12-28
stack: Python 3.11+ · numpy/scipy/pandas · Pydantic v2 + PyYAML · Typer · pytest+Hypothesis · ruff+mypy+pip-audit · (web) FastAPI
---

## Propósito (cerrado con Giuliano el 2026-12-10)
Proyecto con propósito, no negocio: pieza de portfolio de datos (estadística, Monte Carlo,
backtesting honesto, arquitectura limpia) para la búsqueda del primer empleo IT y para
LinkedIn, y para divertirse. A nombre de Giuliano, fuera de la marca Zelwex. Sin apuestas.

Alcance: cualquier partido de selecciones (fechas FIFA, amistosos, eliminatorias, Copa
América, Eurocopa, Mundial) y una web pública gratuita para "jugar" con las predicciones:
partido, ranking, torneos (primero la retro "¿lo vio venir?" del Mundial 2026), próximos
partidos con historial de aciertos, y cómo funciona/backtest. Deploy solo con OK de Giuliano.
Meta: primera semana de enero de 2027.

## Modo de trabajo
Modo autónomo desde 2026-12-10: Claude desarrolla, abre una rama y un PR por RF y mergea
con CI verde. Ideas nuevas o cambios de alcance se charlan antes. Ver [CLAUDE.md](../CLAUDE.md).

## Estado actual
- ✅ F1 cerrado (SRS v1.1). SRS v1.2 (2026-12-10): web pública de solo lectura, RF-015 a
  RF-019 y RNF-010 a RNF-013; arquitectura web en [ADR-011](F2_adr/ADR-011-web-fastapi-ssr-snapshots.md).
- ✅ F2 cerrado (ADR-001 a ADR-004). ADR-005: dataset martj42 (CC0) versionado en el repo.
- ✅ RF-001 (EstimadorElo).
- ✅ Base GZSM: CI (GitHub Actions), CLAUDE.md, constitución, glosario, lint y tipos limpios.
- ✅ RF-002 cerrado: predictor sin defaults, dominio sin I/O (ADR-006), d = 0,2435 con
  corte 2026-06-11 (log-loss 0,921).
- ✅ RF-003/004 Dixon-Coles (ADR-007): MAP con prior débil, ventana por peso, prior Elo para
  equipos con pocos datos. Con corte 2026-06-11: γ = 0,240, ρ = −0,070, 217 equipos.
  Fuera de muestra mejora a la Capa 0 (log-loss 0,861 contra 0,871).
- ✅ RF-005/006/007/009 Capa 2 (ADR-008): forma, H2H y descanso con coeficientes calibrados
  fuera de muestra. H2H = 0,33; forma y descanso ~0. Fuera de muestra: 0,861 → 0,856.
- ✅ RF-010/011/012 Monte Carlo (ADR-009, enmienda ADR-004): torneo en YAML
  ([Mundial 2026](../data/torneos/mundial_2026.yaml)), grupos + mejores terceros + llave,
  vectorizado (100.000 simulaciones en ~1,5 s). Retro del Mundial 2026 con corte 2026-06-11:
  España 2ª favorita (10,1 % en nivel 2) y España–Argentina fue la final más probable en los
  tres niveles.
- ✅ RF-013 (`pipeline correr`) y RF-014 (ADR-010): backtest de partidos por nivel y de torneo.
  Desde 2026-06-11 (649 partidos), log-loss: uniforme 1,099 · Capa 0 0,871 · 0+1 0,861 ·
  0+1+2 0,856. En el Mundial 2026 (104 partidos): 0,851 · 0,851 · 0,818.
- ✅ Web pública (SRS v1.2, ADR-011): FastAPI + HTML del servidor, sin JS ni base de datos,
  modelo actual + retro en memoria, CSP estricta y límite de tasa. Arranca en ~5 s; páginas
  en <10 ms. Capa `aplicacion/` compartida con la CLI. Spec: [RF-015..019](specs/RF-015-019-web.md).
- ✅ Estética de la web (ADR-012): lenguaje visual de Zelwex sin sus signos de marca, fuentes
  autoalojadas (OFL), vitrina con los dos primeros del ranking en el inicio.
- ✅ **Publicada** en Railway (cuenta Zelwex, OK de Giuliano el 2026-12-10):
  https://web-production-3faf86b5.up.railway.app — autodeploy desde `main`.
- ✅ Clubes argentinos (SRS v1.3, RF-020/021, [ADR-013](F2_adr/ADR-013-modelo-de-clubes.md)):
  mismo motor con datos de futbol-argentino-data desde el 2026-12-28 (ADR-014), K=16/V=60 elegidos en 2025, nivel
  final 0+1. Temporada 2026 fuera de muestra (510 partidos): 45,7 % de aciertos, log-loss 1,055 (uniforme
  1,099); los tres niveles rinden casi igual. Página de la final del Clausura (River–Central) con 90'/alargue/penales.
- ✅ Repo público y protegido (2026-12-12): MIT, `SECURITY.md`, Dependabot, secret scanning con
  push protection, CodeQL y ruleset `proteger-main` (PR obligatorio con CI verde y rama al día,
  sin force push ni borrado). Railway espera a CI antes de desplegar.

## Próximo paso inmediato
Estreno de los [pronósticos automáticos](specs/RF-023-025-pronosticos-automaticos.md): el jueves 21/01/2027 sale la
fecha 1 del Apertura. El 25/01, comprobar que la fuente tenga el torneo 2027 con el nombre esperado; si no, planes B y C del
[ADR-014](F2_adr/ADR-014-fuentes-fixture-y-resultados.md). Después, en el orden acordado con Giuliano: fixture automático por API (RF-018), altitud y clima
como factores, Champions/Libertadores (después de enero). Datos oficiales FIFA para el Anexo C.
Decisiones abiertas para Giuliano: tabla oficial de terceros (Anexo C) y desempates sin
enfrentamiento directo ni fair play (ADR-009).

## Backlog (priorizado)
1. [x] RF-002: PrediccionElo (cierre)
2. [x] RF-003: EstimadorDixonColes (MLE con time-decay, Elo como prior)
3. [x] RF-004: PrediccionDixonColes (matriz de goles)
4. [x] RF-005/006/007: factores Capa 2 (forma, H2H, descanso)
5. [x] RF-009: integrador (suma de logits + softmax + desglose)
6. [x] ADR-004 impl: ClassificationEngine
7. [x] RF-010/011/012: Monte Carlo (grupos, llaves, resumen)
8. [x] RF-013: CLI pipeline completo
9. [x] RF-014: backtesting por capas
10. [x] SRS v1.2 (requisitos de la web) + ADR-011
11. [x] Web: RF-015, 016, 017, 019 y historial de aciertos (FastAPI)
12. [ ] Web: RF-018 próximos partidos (falta decidir la fuente del fixture)
13. [x] Dockerfile, README y job de CI de la imagen
13b. [x] Estética de la web con el lenguaje visual de Zelwex (ADR-012)
14. [x] Deploy en Railway (OK de Giuliano, cuenta Zelwex)
15. [x] RF-020/021: clubes argentinos, partido destacado con 90'/120'/penales (ADR-013)
16. [x] Resultado de destacados como acierto/fallo, con el pronóstico congelado
17. [ ] RF-018 con fixture por API (football-data.org o API-Football, a verificar)
18. [ ] Factores altitud y clima (Open-Meteo)
19. [ ] Champions y Libertadores
20. [x] Pronósticos automáticos por fecha, publicados antes del partido y puntuados después
    ([spec](specs/RF-023-025-pronosticos-automaticos.md) construida; estreno el 21/01/2027)

## Ideas para después (no ahora)
F1 (ranking de autos, Plackett-Luce), mercados y cripto, riesgo país en año electoral.
In-play: no por ahora (Giuliano, 2026-12-10).

## Última sesión
2026-12-28 — RF-023 y RF-024: calendario del Apertura 2027 y comandos `registro` (ingerir, publicar, puntuar,
verificar) y corrida diaria en GitHub Actions ([operación](registro/operacion.md)). Ensayo local con el Clausura 2026:
18 fechas publicadas y puntuadas, 240 partidos, log-loss 1,049 contra 1,081 de la referencia histórica y 106 aciertos
contra 104. Ensayo en GitHub hecho en `registro-ensayo`: dos tandas encadenadas y verificadas. Página `/pronosticos`
(RF-025) lista. Falta el ruleset de `registro`, que lo crea Giuliano.
Antes del 21/01/2027 hay que comprobar que la fuente ya tenga el torneo 2027 con el nombre esperado.

2026-12-28 — Especificados y aprobados los pronósticos automáticos (SRS v1.4): fixture oficial de AFA, resultados de
futbol-argentino-data (CC BY-SA, reemplaza a football-data.co.uk: Giuliano no quiere depender de un permiso),
registro inmutable en una rama aparte y corrida diaria en GitHub Actions.
`ARG.csv` volvió a bajar bien (6.490 partidos, hasta la final del 12/12). River–Belgrano terminó 4-0.

2026-12-28 — Revisión de seguridad con Giuliano. Decidió que la web siga en la cuenta de Railway
de Zelwex, con mejoras. En el repo: límite de estáticos por IP (300 por minuto), imágenes por hash,
IP del cliente por `X-Real-IP` (ADR-011, enmienda) y los PRs de Dependabot de fastapi, pyyaml,
uvicorn, mypy e hypothesis. La imagen pasó a Python 3.15 (PR 30) y uv 0.14 (PR 31): los tests pasan
en 3.15 y los modelos salen idénticos a los de 3.13. CI corre los tests en 3.11 y en el Python
del Dockerfile. En Railway, fuera del repo: tope de 1 GB y 1 vCPU, y CDN prendida (purga en cada deploy). Probado en producción con la
CDN: el límite corta en 60 páginas y 300 estáticos, no se esquiva falsificando cabeceras y una IP
no bloquea a otra. El límite de gasto de la cuenta sigue compartido con sus otros proyectos.
Próximo paso: especificar los pronósticos automáticos y esperar su OK antes de construir.

2026-12-19 — Destacado del Trofeo de Campeones 2026 (River Plate vs Belgrano, Kempes, sede
neutral). El dataset de clubes sigue al 2026-12-06: falta la final del Clausura del 12/12, por
eso el inicio todavía la muestra como próximo destacado (ítem 16 del backlog).

2026-12-12 — Seguridad del repo cerrada (ajustes aplicados por Giuliano y verificados por API).
Tablas de la web: CSS versionado por contenido (un navegador con el CSS viejo en caché mostraba
el texto de las ventanitas dentro de los encabezados) y tablas más compactas en el teléfono, con
el nombre fijo al deslizar.

2026-12-11 — Web publicada en Railway. Modelo de clubes y página de la final del Clausura
2026 (River Plate vs Rosario Central), con probabilidades de 90 minutos, alargue y penales.

2026-12-10 — Se cerró el propósito y el alcance con Giuliano. Base GZSM y CI mergeadas,
RF-002 cerrado y RF-003 a RF-014 implementados: el MVP de la CLI está completo.
