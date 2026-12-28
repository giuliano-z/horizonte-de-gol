# ADR-015 — Registro público en una rama aparte, escrito por GitHub Actions y leído por la web

*Fecha: 2026-12-28 · Estado: aceptado · Decide: Giuliano (OK del 2026-12-28)*
*Relacionado: [spec](../specs/RF-023-025-pronosticos-automaticos.md) · [ADR-011](ADR-011-web-fastapi-ssr-snapshots.md) · [ADR-014](ADR-014-fuentes-fixture-y-resultados.md)*

## Contexto
Hay que correr algo todos los días, guardar pronósticos que nadie pueda cambiar sin que se note y
mostrarlos. La web vive en una cuenta de Railway que comparte un límite de gasto de US$ 40 con otros
proyectos de Giuliano, y `main` solo acepta PRs con CI verde.

## Decisión
- **GitHub Actions hace el trabajo**, una vez por día y a pedido. Es [gratis en repos públicos](https://docs.github.com/en/actions/concepts/billing-and-usage).
  Cada corrida actualiza resultados, puntúa y, si toca, publica. Si no hay nada nuevo, no escribe.
- **Los datos van a una rama `registro`**, separada del código: dataset, un JSON por tanda, puntajes y un archivo
  agregado para la web, con su licencia.
- **Inmutable quiere decir que cualquier cambio se nota**, no que sea imposible. Un ruleset prohíbe el force push y
  el borrado de la rama, así que todo cambio queda en el historial de git. La corrida rechaza cambios a pronósticos
  existentes, cada archivo lleva la huella del anterior y un comando público verifica las dos cosas (R18).
- **La hora** la pone el comando que calcula la tanda, y su commit tiene que ser de los 15 minutos siguientes: lo
  comprueba la verificación. Se puede contrastar con la corrida de GitHub mientras GitHub la conserve. El dueño del repo podría desactivar el ruleset: es una garantía razonable para un
  proyecto personal, no una prueba ante terceros.
- **La web lee el archivo agregado** desde una URL fija de GitHub cada 30 minutos, en segundo plano, con límite de
  tiempo y tamaño y esquema estricto. Ningún visitante dispara descargas.
- **Dos trabajos separados:** el que descarga y calcula tiene permiso de solo lectura; el que publica solo
  recibe los archivos ya validados y puede escribir. No corre con PRs ajenos ni usa secretos propios.

## Costo y riesgo para Railway
- **Costo:** ningún servicio, base ni volumen nuevo. Se agrega una lectura chica cada 30 minutos. No hay un
  redeploy por fecha, que reentrenaría los cuatro modelos en cada build.
- **Riesgo nuevo:** la web pasa a hacer pedidos salientes. El destino es fijo y no depende de lo que escriba el
  visitante. Si GitHub se cae, se muestra la última copia (N10).
- **Peor caso:** quien tome el control de la automatización puede agregar, cambiar o borrar datos
  del registro (queda a la vista en git), pero no cambiar el código de `main` ni llegar a Railway: no tiene ninguna credencial de esa cuenta.

## Alternativas descartadas
- **Cron y base de datos en Railway:** suma gasto y superficie en la cuenta compartida.
- **Un PR a `main` por fecha:** los PRs que abre Actions con su token [esperan aprobación manual](https://docs.github.com/en/actions/concepts/security/github_token)
  para correr CI. Evitarlo exige guardar otra credencial o debilitar la protección de `main`.
- **Una tarea programada de Claude:** consume tokens y el sistema dejaría de andar solo.
- **Sello de tiempo externo (blockchain):** no hace falta para este nivel de confianza.

## Consecuencias
- Enmienda a ADR-011 y RNF-012: la imagen sigue sin descargar nada al construirse, pero la web lee el registro.
- **Giuliano crea el ruleset de `registro`** (un paso en GitHub; el agente no puede cambiar ajustes).
- Actions puede [demorar o saltear](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
  una corrida. Con publicación el jueves quedan más corridas antes del domingo; lo que se juegue antes de publicar no cuenta.
- GitHub apaga las corridas programadas tras 60 días sin actividad en el repo. Entre torneos hay que revisarlo.
- Si una corrida falla, GitHub [le avisa a quien creó el workflow](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs).

## Señal de cambio
Que se pierda una tanda por demoras de Actions, que hagan falta datos en vivo o que el registro pase los 50 MB.
