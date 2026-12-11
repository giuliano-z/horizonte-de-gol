# ADR-012 — Estética de la web: lenguaje visual de Zelwex, sin sus signos de marca

*Fecha: 2026-12-10 · Estado: aceptado · Decide: Giuliano (pidió la estética de Zelwex); Claude propuso el alcance*
*Relacionado: [estado](../estado.md) · [ADR-011](ADR-011-web-fastapi-ssr-snapshots.md) · [SRS v1.2 RNF-011 y RNF-013](../F1_srs.md)*

## Contexto
La primera versión de la web usaba un tema verde genérico. Giuliano pidió que los elementos de
diseño y los colores sigan la estética de Zelwex, su marca. A la vez, el propósito acordado
deja a Horizonte de Gol fuera de la marca Zelwex y a nombre de Giuliano.

## Decisión
- **Se toma el lenguaje visual, no la marca.** Página blanca con una sola cuadrícula fina
  (#DCE7F1, celdas de 64 px; 48 px en el teléfono), Newsreader 500 en títulos, Figtree 400 en
  texto, Chivo Mono 400 en etiquetas (mayúsculas, 0,06 em), remate de título en azul #2C679A,
  botones celestes #75AAD6 con texto noche, pie oscuro #0A131F, esquinas rectas y sin sombras.
- **No se usan** el monograma, el logotipo, el nombre Zelwex ni sus piezas gráficas. El nombre
  "Horizonte de Gol" se escribe en Newsreader, como texto, y el favicon es propio.
- **Barra de probabilidades:** azul (A), gris #B4C0CC (empate) y celeste (B), separados por una
  línea blanca y con muestras de color en la leyenda; el porcentaje siempre va en texto.
- **Tipografías autoalojadas** en `web/estaticos/fuentes/` (SIL OFL 1.1, licencia en
  `LICENCIAS.txt` junto a los archivos). La CSP sigue sin permitir otros orígenes.
- **Sin modo oscuro ni movimiento.** La dirección de origen descarta la web oscura, y la web
  sigue sin JavaScript (RNF-011).

## Alternativas descartadas
- **Mantener el verde:** no es lo que pidió Giuliano.
- **Usar también el logotipo y el signo de Zelwex:** contradice el propósito (proyecto a nombre
  propio, fuera de la marca).
- **Cargar las fuentes desde Google Fonts:** obliga a abrir la CSP a otro origen y filtra la IP
  de cada visita a un tercero.

## Señal de cambio
- Giuliano decide sumar Horizonte de Gol a la marca Zelwex: entonces sí entran logotipo y nombre.
- Lighthouse o un teléfono lento muestran que Newsreader (132 KB) frena la primera carga: se
  recorta a los pesos usados o se precarga solo Figtree.

## Enmienda 2026-12-11: banderas, ventanitas y explicaciones
Giuliano pidió banderas, una ventanita al pasar el mouse por las probabilidades y más
explicaciones. Duda de la estética Zelwex, pero la mantiene por marca.
- **Banderas** de [flag-icons](https://github.com/lipis/flag-icons) (MIT), autoalojadas en
  `web/estaticos/banderas/` con su licencia; solo las de selecciones activas. Van en `<img>`,
  así que un SVG no puede ejecutar nada, y la CSP no cambia. Las regiones sin estado propio, o
  cuya bandera de juego no es la del territorio (Taiwán juega como China Taipéi), van sin
  bandera. Clubes sin escudo: son marcas registradas.
- **Ventanitas sin JavaScript:** CSS con `:hover` y `:focus` sobre un elemento enfocable; el
  texto está en el HTML, así que lo lee un lector de pantalla y funciona con teclado. En el
  teléfono se muestran como una franja fija abajo. La barra SVG suma `<title>` por segmento.
- **Explicaciones** en `<details>` ("¿Cómo se lee esto?") y signos de pregunta junto a cada
  término técnico (Elo, goles esperados, log-loss, capas).
