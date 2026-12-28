# Changelog

## Pronósticos automáticos: cálculo y puntaje (2026-12-28)

### Añadido
- Calendario del Apertura 2027 (225 partidos), del sorteo oficial de AFA y cruzado con TNT Sports.
- Comandos `registro ingerir`, `publicar`, `puntuar` y `verificar`: calculan los pronósticos de cada fecha en archivos
  encadenados por huella, los puntúan contra dos referencias y comprueban que ninguno haya cambiado (RF-023 y RF-024).
- Página [`/pronosticos`](https://web-production-3faf86b5.up.railway.app/pronosticos): la próxima fecha, el historial con
  aciertos y errores y el acumulado contra dos referencias (RF-025). Lee la rama `registro` cada 30 minutos.
- Corrida diaria en GitHub Actions que escribe la rama `registro` ([operación](docs/registro/operacion.md)).

## Datos de clubes con licencia abierta (2026-12-28)

### Cambiado
- Los resultados de la liga argentina vienen de futbol-argentino-data (Wikipedia, CC BY-SA 4.0) en vez de
  football-data.co.uk. El dataset arranca en febrero de 2012, marca las canchas neutrales y suma hora, fase y página
  de origen. En 2026 el modelo rinde igual (ADR-013, enmienda).
- Los dos partidos destacados muestran congelado el pronóstico publicado antes de jugarse, con su resultado y si
  acertó. Antes se recalculaban en cada arranque.

### Quitado
- Comando `datos importar-football-data`; lo reemplaza `datos importar-futbol-argentino`.

## Refuerzo de seguridad (2026-12-28)

### Añadido
- Límite de 300 archivos estáticos por minuto e IP (`HDG_LIMITE_ESTATICOS_POR_MINUTO`), aparte
  del de páginas. Antes no tenían límite.

### Cambiado
- Imágenes de Python y `uv` del Dockerfile fijadas por hash, con revisión semanal de Dependabot.
- El límite por IP usa `X-Real-IP` en vez de `X-Forwarded-For`: con la CDN de Railway delante,
  todos los visitantes compartían el mismo cupo.

## Tablas de la web (2026-12-12)

### Corregido
- La hoja de estilos se pide con una huella de su contenido (`estilo.css?v=...`). Un navegador
  que tenía en caché el CSS anterior mostraba el texto de la ventanita del Elo dentro del
  encabezado y estiraba la tabla.

### Cambiado
- En el teléfono, las tablas tienen celdas más compactas, encabezados en dos líneas y el nombre
  del equipo fijo al deslizar hacia el costado.

## Licencia (2026-12-11)

### Añadido
- Licencia MIT para el código (`LICENSE`, `pyproject.toml`, README). Los datos y recursos de
  terceros conservan las suyas.

## Banderas y explicaciones en la web (2026-12-11)

### Añadido
- Banderas de las selecciones (flag-icons, MIT) en ranking, partido, retro, aciertos e inicio.
- Ventanitas al pasar el mouse o enfocar con el teclado: qué significa cada porcentaje
  ("si este partido se jugara 100 veces...") y cada término técnico. Sin JavaScript.
- Explicaciones desplegables en Partido, Retro y Aciertos. Ver
  [ADR-012](docs/F2_adr/ADR-012-estetica-visual-de-la-web.md) (enmienda).

## Repo público (2026-12-11)

### Añadido
- README pensado como portfolio, con capturas, resultados y resumen en inglés.
- `SECURITY.md` (reporte privado de vulnerabilidades) y Dependabot (uv, Actions, Docker).

### Cambiado
- CI: acciones fijadas por commit y `pull_request` solo contra `main`.

## Clubes argentinos (2026-12-11)

### Añadido
- Modelo de clubes con datos de football-data.co.uk (solo resultados) y config propia
  ([ADR-013](docs/F2_adr/ADR-013-modelo-de-clubes.md), [spec](docs/specs/RF-020-021-clubes.md)).
- Páginas `/clubes` (ranking y aciertos de la temporada) y `/clubes/{slug}` (partido
  destacado). Primera: final del Clausura 2026, River Plate vs Rosario Central.
- Probabilidades de eliminación directa: 90 minutos, alargue y penales
  (`capa3_montecarlo/eliminacion.py`), que también usa el Monte Carlo.
- Comando `datos importar-football-data` y `data/destacados.yaml`.

### Cambiado
- `scripts/generar_artefactos.sh` acepta dataset y config.
- El inicio muestra el próximo partido destacado en vitrina.

## Estética de la web (2026-12-10)

### Cambiado
- La web adopta el lenguaje visual de Zelwex sin sus signos de marca
  ([ADR-012](docs/F2_adr/ADR-012-estetica-visual-de-la-web.md)): cuadrícula fina, Newsreader,
  Figtree y Chivo Mono autoalojadas, azul y celeste, pie oscuro, esquinas rectas.
- El inicio muestra en vitrina el partido entre los dos primeros del ranking y las tres
  secciones en columnas. Favicon nuevo.

## Web pública (2026-12-10)

### Añadido
- `horizonte_de_gol/web/`: páginas Partido, Ranking, retro del Mundial 2026, Aciertos y Cómo
  funciona, sin JavaScript, con nombres en castellano. Ver [spec](docs/specs/RF-015-019-web.md).
- Middleware de seguridad (RNF-013): CSP sin scripts, solo GET/HEAD, Host permitido, límite de
  tasa por IP, errores genéricos y log sin IP ni query.
- `horizonte_de_gol/aplicacion/`: casos de uso que comparten CLI y web (cargar modelo,
  preparar y simular torneo, llave real, test set).
- `MatrizGoles.marcadores_mas_probables(k)`.
- Dockerfile (artefactos generados en el build, usuario no root, `/salud`), job de CI que
  construye la imagen y la prueba, `scripts/generar_artefactos.sh` y README nuevo.

### Cambiado
- Tests HTTP con `httpx2` (Starlette deprecó `httpx` en su TestClient).

## SRS v1.2 — Web pública (2026-12-10)

### Añadido
- SRS v1.2: RF-015 a RF-019 (Partido, Ranking, retro del Mundial 2026, próximos partidos e
  historial de aciertos, cómo funciona) con EARS y comportamiento no deseado; RNF-010 a
  RNF-013 (rendimiento, accesibilidad, despliegue y seguridad de la web); §5 OWASP revisado.
- [ADR-011](docs/F2_adr/ADR-011-web-fastapi-ssr-snapshots.md): FastAPI + HTML del servidor,
  dos modelos en memoria, precálculo al arrancar y sin base de datos.

## RF-013/014 — Pipeline completo y backtesting por capas (2026-12-10)

### Añadido
- `pipeline correr <torneo.yaml>`: cada partido de grupo con P, goles esperados, marcador
  más probable y desglose, más el resumen Monte Carlo.
- `backtest partidos`: accuracy, Brier y log-loss por nivel sobre el mismo test set, con la
  referencia uniforme y aviso de fuga de datos.
- `backtest torneo`: el Monte Carlo de un torneo jugado contra la llave real (con penales).
  Ver [ADR-010](docs/F2_adr/ADR-010-backtesting-partidos-y-torneo.md).
- `elo calcular` guarda `datos_hasta`; el dataset conserva la columna `torneo`; el YAML del
  torneo declara su `competicion`.

### Métricas (artefactos con corte 2026-06-11)
- 649 partidos desde el corte, log-loss: uniforme 1,099 · 0 0,871 · 0+1 0,861 · 0+1+2 0,856.
- Mundial 2026 (104 partidos): 0,851 · 0,851 · 0,818; accuracy 0+1+2 = 66,3 %.

## RF-010/011/012 — Monte Carlo de torneo (2026-12-10)

### Añadido
- Torneo en YAML (`data/torneos/mundial_2026.yaml`) con `cargar_torneo` (Pydantic) y
  `DefinicionTorneo` (coherencia de grupos y llave).
- `ordenar_por_criterios` y `ClassificationEngine` (ADR-004) con la misma lógica de desempate.
- Simulador vectorizado: partido de grupo en dos pasos (G/E/P del pipeline, marcador
  Dixon-Coles condicionado), mejores terceros, llave con alargue y penales, anfitrión local.
  Ver [ADR-009](docs/F2_adr/ADR-009-montecarlo-vectorizado-llave-terceros.md).
- CLI: `simular torneo` con `--nivel`, `--n`, `--seed`, `--ordenar-por` y `--salida`; avisa
  si los artefactos son posteriores al inicio del torneo.

### Métricas (Mundial 2026, corte 2026-06-11, 100.000 simulaciones)
- ~1,5 s por corrida. España (campeona real) 2ª favorita en los tres niveles; la final real
  España–Argentina fue la más probable en los tres.

## RF-005/006/007/009 — Capa 2: forma, H2H, descanso e integrador (2026-12-10)

### Añadido
- Factores `forma`, `h2h` y `descanso` (antisimétricos, delta = ±c·x) y `plantel` no aplicado.
- `integrar()` / `IntegradorCapa2`: logits con el empate de referencia, softmax y desglose por
  factor (`ContribucionFactor`).
- `HistorialPartidos`: contexto de cada partido con solo partidos anteriores.
- Calibración de coeficientes fuera de muestra (ventana de 730 días, base re-estimada cada 90)
  y `capa2_store`. Ver [ADR-008](docs/F2_adr/ADR-008-capa2-coeficientes-calibrados.md).
- CLI: `capa2 calibrar` y `predecir completo --nivel` con base, final y desglose.
- `PipelineBuilder` toma el coeficiente del override de la config o del artefacto; sin
  ninguno, falla.

### Métricas (corte 2026-06-11)
- Coeficientes: h2h 0,331 · forma 0,022 · descanso −0,011.
- Log-loss fuera de muestra (649 partidos): Capa 1 0,861 → Capa 2 0,856.

## RF-003/004 — Dixon-Coles: ataque, defensa y matriz de marcadores (2026-12-10)

### Añadido
- `EstimadorDixonColes` (RF-003): MAP con time-decay ξ, prior N(0, σ²) sobre α/β, ventana por
  peso mínimo, gradiente analítico y prior Elo (regresión) para equipos con menos de 5
  partidos, marcados de baja confianza. Ver [ADR-007](docs/F2_adr/ADR-007-dixon-coles-map-ventana-prior-elo.md).
- `Capa1Predictor` (RF-004): matriz 9×9, P(G/E/P) agregados, marcador más probable y marca de
  baja confianza; parámetros `por_defecto` para equipos desconocidos.
- `ParametrosCapa1`, `ParametrosEquipoDC`, `DiagnosticoDixonColes`; `ArtefactosModelo.capa1`.
- `PipelineBuilder` arma la Capa 1 con sus parámetros y falla explícito si faltan.
- `dixon_coles_store` con escritura atómica y errores con el comando a correr.
- CLI: `dixon-coles estimar --fecha-corte` y `predecir dc`.
- Config: `peso_minimo_partido` y `sigma_prior` en `capa1_dixon_coles`.

### Métricas (corte 2026-06-11)
- 6.172 partidos, 217 equipos estimados, 120 de baja confianza, 0,2 s.
- μ = 0,097 · γ = 0,240 · ρ = −0,070.
- Fuera de muestra (649 partidos hasta 2026-11-17): log-loss 0,861 (Capa 0: 0,871),
  Brier 0,504 (0,511), accuracy 62,1 % (62,9 %).

## RF-002 — cierre: dominio sin I/O y predictor sin defaults (2026-12-10)

### Cambiado
- `Capa0Predictor` exige `ParametrosCapa0` (ratings, d, ventaja local, rating inicial): se
  eliminaron los defaults `ratings=None, d=0.3` que permitían predicciones con datos inventados.
- La ventaja de local sale de la config (`capa0_elo.ventaja_local`); antes estaba fija en 100.
- `EstimadorElo.estimar()` devuelve los ratings y `calibrar_d()` devuelve un
  `ResultadoCalibracionD`; ninguno lee ni escribe archivos (ADR-006).
- La calibración usa la misma regla de actualización que el estimador (`recorrer_historico`) y
  la config, en vez de constantes duplicadas, y evalúa el log-loss vectorizado con numpy.
- `ratings_store` guarda `d_calibrado: null` hasta calibrar (antes, un placeholder 0.0) y la
  metadata de calibración; `cargar_parametros_capa0` falla con el comando a correr.
- CLI: `elo calcular` acepta `--fecha-corte` y `--config`; `predecir elo` usa `--sede local|neutral`
  y avisa por stderr si un equipo no tiene historial.

### Añadido
- Spec RF-002 (EARS), ADR-006 y test de arquitectura del dominio.

### Métricas (dataset completo, corte 2026-06-11)
- `d_calibrado`: 0.2435 · `log_loss`: 0.9212 · 49.444 partidos · 2,28 % con clamp.

## RF-002 — Predicción Elo + Davidson y calibración de d (2026-06-19)

### Añadido
- **Predictor Elo + Davidson** (`capa0_elo/predictor.py`): modelo Davidson simplificado con
  clamp + renormalización para mismatches extremos. Invariante de suma < 1e-6.
- **Calibrador rolling** (`capa0_elo/calibrador.py`): calibración de d (draw propensity)
  sobre training set histórico, reconstruyendo ratings rolling partido a partido.
  Optimización con `scipy.optimize.minimize_scalar`.
- **Módulo `_formulas.py`**: funciones compartidas `expected_score` y `actualizar_elo`
  extraídas del estimador para reuso entre estimador y calibrador.
- **CLI `elo calibrar`**: comando para calibrar d sobre dataset histórico.
- **CLI `predecir elo`**: comando para predecir W/D/L de un partido.
- **Tests**: 15 tests de predictor, 9 tests de calibrador, 1 test E2E de integración.
- **Cobertura**: 100% en archivos nuevos de capa0_elo.

### Métricas de calibración E2E (dataset real, corte 2022-01-01)
- `d_calibrado`: 0.2873
- `log_loss_final`: 0.9421
- `n_partidos_training`: 46,891
- `n_partidos_clampeados`: 1,243 (2.65%)
- `iteraciones`: 23

### Cambios estructurales
- `Capa0Predictor` como adapter sobre `predecir()`: implementa `CapaPredictiva`
  (Protocol) para compatibilidad con PipelineBuilder. Toma ratings y d en el
  constructor, mapea `ContextoPrediccion` → parámetros de `predecir()`.
- `expected_score` y `actualizar_elo` extraídas a `_formulas.py` (módulo privado)
  para reuso entre estimador y calibrador.
