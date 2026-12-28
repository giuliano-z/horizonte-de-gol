# ADR-011 — Web pública: FastAPI + HTML del servidor, modelos en memoria y sin base de datos

*Fecha: 2026-12-10 · Estado: aceptado · Decide: Claude (modo autónomo), sobre el alcance acordado con Giuliano*
*Relacionado: [estado](../estado.md) · [SRS v1.2 §3.2](../F1_srs.md) · [ADR-001](ADR-001-sin-framework-aplicacion.md) · [ADR-006](ADR-006-dominio-sin-io-y-artefactos.md) · [constitución](../constitucion.md)*

## Contexto
El 2026-12-10 el alcance sumó una web pública y gratuita (SRS v1.2, RF-015 a RF-019) para
que cualquiera pruebe el modelo y como pieza de portfolio. Tiene que ser barata de operar
(el servidor de Giuliano en Railway, un contenedor), segura por estar expuesta, rápida en
el celular y honesta con lo que muestra. ADR-001 descartó un framework de aplicación
para el motor; acá la pregunta es cómo exponerlo sin contaminar el dominio.

## Decisión
- **FastAPI + Jinja2, HTML renderizado en el servidor.** Formularios GET, sin JavaScript
  obligatorio y un solo CSS propio. Las URLs son compartibles (`/partido?a=Argentina&b=Brasil&sede=neutral`),
  que es lo que se pega en LinkedIn.
- **`horizonte_de_gol/web/` es otro composition root**, al lado de `cli/`: carga
  artefactos con `infrastructure/`, arma el dominio y no tiene lógica de modelo. El test de
  arquitectura ya prohíbe que `domain/` importe `web`.
- **Capa de aplicación compartida.** Lo que hoy reusan los comandos (cargar el modelo,
  presentar una predicción, preparar y simular un torneo, evaluar un backtest) se mueve a
  `horizonte_de_gol/aplicacion/`, sin Typer ni FastAPI, para que la web no importe `cli/`.
  El CLI queda como adaptador fino encima.
- **Dos modelos en memoria, cargados al arrancar:** el *actual* (todos los datos) y el
  *retro* (corte 2026-06-11). Las rutas a sus artefactos vienen por variables de entorno.
- **Todo lo caro se precalcula al arrancar** (RNF-010): Monte Carlo de la retro por nivel
  (100.000 simulaciones, seed fija), evaluación contra la llave real, backtest por nivel e
  historial de aciertos. Queda en un `SnapshotWeb` inmutable. Por request solo se predice
  un partido (microsegundos) y se renderiza.
- **Sin base de datos ni estado por usuario.** No hay nada que guardar: los datos vienen
  del dataset versionado y los artefactos se generan en el build de la imagen.
- **Seguridad (RNF-013):** listas cerradas para toda entrada (selecciones conocidas, sedes,
  niveles), autoescape, middleware de cabeceras (CSP con `script-src 'none'`, nosniff,
  frame-ancestors, Referrer-Policy, HSTS bajo HTTPS), solo GET/HEAD, `/docs` y
  `/openapi.json` apagados, errores genéricos sin stack trace, límite de tasa por IP en
  memoria con tabla acotada. Si se configura que hay un proxy de confianza delante
  (Railway), la IP es la de `X-Real-IP`, que ese proxy pisa siempre (ver enmienda); si no, la
  del socket. `/salud` queda exento y el log
  no guarda IPs.
- **Un proceso uvicorn, un worker.** El límite de tasa y el snapshot viven en memoria; con
  un worker son consistentes.

## Alternativas descartadas
- **SPA + API JSON:** más JavaScript, más superficie y peor para compartir links con
  vista previa. No aporta nada que el SSR no dé para páginas de lectura.
- **Sitio estático pregenerado:** la página Partido cruza ~220 selecciones × 3 sedes
  (≈145.000 páginas); no escala y obliga a JS para elegir.
- **Streamlit o similar:** rápido de armar, pero oculta el backend que es justamente lo
  que se quiere mostrar, y no deja controlar cabeceras ni rendimiento.
- **Monte Carlo a pedido:** 100.000 simulaciones tardan ~1,5 s; expuesto públicamente es
  una invitación a tumbar el servidor. Si se quiere un simulador "qué pasaría si", va con
  N chico, cola y límite propio (otro ADR).

## Consecuencias
- El arranque tarda unos segundos más (precálculo); se mide en RNF-010 (≤ 60 s).
- Actualizar datos = regenerar artefactos y redeployar la imagen. Está bien para un
  dataset que cambia con cada fecha FIFA, no para resultados en vivo (RF-W03 sigue afuera).
- La capa `aplicacion/` es código nuevo a mantener, pero reemplaza duplicación entre
  comandos y web.

## Señal de cambio
Revisar si la web cambia de hosting o de proxy (hay que confirmar que pisa `X-Real-IP`), si hace falta más de una instancia (el límite de tasa en memoria deja de servir),
si aparece algo por usuario (cuentas, favoritos, predicciones propias) o si se agregan
datos en vivo (fixtures o resultados por API).

## Enmienda (2026-12-28): IP real detrás de la CDN
La versión original usaba el último salto de `X-Forwarded-For`. Al prender la CDN de Railway, ese
salto pasó a ser la propia CDN: un visitante que agotaba su cupo bloqueaba a los demás (medido en
producción; la CDN se apagó enseguida). Se pasa a `X-Real-IP`, la cabecera que Railway documenta
para la IP del cliente. Con otro proxy delante, `HDG_PROXY_DE_CONFIANZA=1` solo es seguro si ese
proxy pisa `X-Real-IP`; si solo lo reenvía, el cliente puede falsificarla.
