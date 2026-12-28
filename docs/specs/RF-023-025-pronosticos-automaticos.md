# Spec RF-023 a RF-025 — Pronósticos automáticos con rendición de cuentas
*Módulo: Cambiar (funcionalidad) · Fecha: 2026-12-28 · Dueño: Claude (modo autónomo) · Estado: aprobada por Giuliano el 2026-12-28*
*Relacionado: [estado](../estado.md) · [ADR-014](../F2_adr/ADR-014-fuentes-fixture-y-resultados.md) · [ADR-015](../F2_adr/ADR-015-registro-inmutable-y-automatizacion.md) · [ADR-013](../F2_adr/ADR-013-modelo-de-clubes.md)*

## Para qué
Un acierto suelto no demuestra nada, y hoy cada partido se elige y se carga a mano. El sistema
pasa a pronosticar **todos** los partidos de la Liga Profesional antes de que se jueguen, a
cargar los resultados y a mostrar el historial completo, errores incluidos, contra una
referencia simple. Estreno: fecha 1 del Apertura 2027, fin de semana del 24/01/2027.

## Qué cambia del alcance
- El SRS dice "sin integraciones en vivo". Con esto, un proceso descarga resultados de internet
  de forma periódica. **Sigue sin haber API keys ni cuentas nuevas**, y la CLI y el build siguen offline.
- RNF-012 dice que la web no descarga nada al ejecutarse. Pasa a leer un solo origen fijo: el
  registro público de este mismo repo.
- El SRS sube a v1.4 con RF-023, RF-024 y RF-025 y estas dos enmiendas.

## Vocabulario
- **Tanda de publicación:** los partidos que se publican juntos: una fecha del torneo o una ronda de playoffs.
- **Registro:** los archivos con pronósticos, resultados y puntajes, en la rama `registro`.
- **En término:** pronóstico publicado antes del inicio real del partido.
- **Referencia local:** "siempre gana el local". **Referencia histórica:** dar siempre las frecuencias
  2021-2025 de la liga (42,6 % local, 31,5 % empate, 26,0 % visitante).

## Requisitos (EARS)

### RF-023: Publicar los pronósticos de cada tanda
- **R1:** CUANDO falten 3 días o menos para la fecha oficial de una tanda (el jueves, para una fecha
  de domingo), esa fecha no haya pasado y la tanda no esté publicada, el sistema publicará juntos los
  pronósticos de sus partidos que no tengan resultado.
- **R2:** Cada pronóstico tendrá: torneo, tanda, local, visitante, sede, P(G/E/P) a los 90 minutos,
  goles esperados y marcador más probable.
- **R3:** Cada archivo de tanda tendrá: hora de publicación en UTC, "datos hasta", versión del código
  (commit), huella del dataset y de la config, enlace a la corrida y huella del archivo anterior.
- **R4:** El modelo será el de clubes, nivel 0+1 (ADR-013). Antes de cada tanda se recalculan ratings y
  parámetros con los resultados nuevos; la config (K, ventaja, ξ, prior) queda congelada todo el torneo.
- **R5:** DONDE un club no tenga partidos en el dataset, el sistema usará el rating inicial (RF-001) y
  marcará el pronóstico con "pocos datos". Cuenta igual en el puntaje.
- **R6:** El mismo commit, dataset y config darán los mismos números (RNF-003), así que cualquiera
  puede recalcular un pronóstico publicado.

### RF-024: Cargar resultados y puntuar
- **R7:** CUANDO la fuente publique resultados nuevos, el sistema los incorporará al dataset del registro
  y puntuará los partidos pronosticados que ya terminaron.
- **R8:** El puntaje se calculará sobre el resultado de los 90 minutos. Acierto (el resultado más probable
  fue el que pasó; si hay empate de probabilidades vale el orden local, empate, visitante) para el modelo y
  las dos referencias; log-loss y Brier, para el modelo y la referencia histórica. Siempre sobre los mismos partidos.
- **R9:** DONDE un partido se postergue, el pronóstico original seguirá valiendo y se puntuará cuando se juegue.
- **R10:** DONDE un partido sea de playoffs, su resultado de los 90 minutos se cargará por PR en `main` con su
  fuente, porque el dataset suma los goles del alargue al marcador. Hasta entonces figura "pendiente" y no
  puntúa. La clasificación por alargue o penales se muestra aparte y no entra en el puntaje.
- **R11:** Los puntajes serán siempre recalculables desde pronósticos y resultados, con un comando de la CLI.

### RF-025: Página del historial
- **R12:** CUANDO el visitante abra `/pronosticos`, el sistema mostrará la próxima tanda con su hora de
  publicación y el historial completo: pronóstico, resultado y si acertó, sin filtrar los errores.
- **R13:** El sistema mostrará el acumulado del modelo contra las dos referencias, con la cantidad de partidos.
- **R14:** MIENTRAS haya menos de 100 partidos puntuados, el sistema avisará que son pocos para sacar conclusiones.
- **R15:** Cada tanda enlazará a su archivo público en GitHub, para comprobar cuándo se publicó.
- **R16:** River–Central (12/12) y River–Belgrano (19/12) se mostrarán en "Antes del sistema automático",
  fuera del acumulado: se eligieron a mano y no se publicaron con estas reglas.
- **R17:** Las páginas de esos dos destacados mostrarán, congelado, todo lo que se publicó: 90 minutos,
  alargue, penales y campeón de una misma versión. Hoy se recalculan al arrancar: al actualizar el dataset,
  cambiarían después de jugado el partido.
- **R18:** Un comando de la CLI verificará el registro: que la cadena de huellas cierre y que cada archivo de
  tanda tenga un solo commit, el que lo creó. Correrá antes de cada publicación y cualquiera podrá usarlo.
- **R19:** El registro tendrá un archivo agregado, el único que lee la web, y un README con la licencia
  CC BY-SA 4.0 y la atribución de los datos.

## Comportamiento no deseado (obligatorio)
- **N1:** SI ya existe el archivo de una tanda, ENTONCES el sistema no lo modifica: termina sin cambios.
- **N2:** SI una corrida intenta cambiar o borrar un pronóstico del registro, ENTONCES falla antes de publicar.
- **N3:** SI el partido empezó antes de la hora de publicación, ENTONCES se muestra "fuera de término" y no
  cuenta. SI la fuente no trae la hora, solo cuenta si se publicó antes del día del partido.
- **N4:** SI la fuente no responde, baja vacía, pierde columnas o trae menos partidos que la vez anterior,
  ENTONCES el sistema conserva los datos anteriores, publica igual la tanda que toque con su "datos hasta" y
  después termina en error visible. Una baja legítima de partidos se acepta por PR.
- **N5:** SI la fuente trae un club que no está en la tabla de nombres, ENTONCES vale lo mismo que en N4 y el
  error nombra al club.
- **N6:** SI pasaron 7 días de la fecha de un partido sin resultado, ENTONCES figura "sin resultado" y la
  página muestra cuántos hay.
- **N7:** SI la fuente corrige un marcador, ENTONCES se recalcula el puntaje y queda el cambio en el
  historial de git; el pronóstico no se toca.
- **N8:** SI 7 días después de la fecha oficial no hay ningún resultado de una tanda, ENTONCES el sistema avisa en
  la corrida, sin frenar la publicación de las siguientes.
- **N9:** SI la fecha oficial ya pasó y la tanda no se publicó, ENTONCES figura "no publicada" para siempre. SI al
  publicar un partido ya tiene resultado, ENTONCES ese partido figura "no publicado". Nunca se completan después.
- **N10:** SI la web no puede leer el registro, o el archivo agregado no cumple el esquema, supera 2 MB o redirige a otro sitio, ENTONCES
  usa la última copia válida e indica su fecha; sin copia, dice "no disponible". El resto del sitio sigue.
- **N11:** SI un partido se suspende, se anula o se define por escritorio, ENTONCES se excluye por PR con motivo y
  fuente, y sigue visible como excluido.
- **N12:** SI en cancha neutral la fuente invierte local y visitante (football-data.co.uk lo hizo en la final del 12/12), ENTONCES el
  sistema reordena el resultado; en la fase regular, una pareja invertida es un error.

## Qué se puede esperar
Medido el 2026-12-28 con la fuente propuesta, sobre los 510 partidos de 2026, sin que el modelo viera cada resultado antes:

| Pronosticador | Aciertos | Log-loss (más bajo es mejor) |
|---|---|---|
| Modelo actualizado cada semana (R4) | 45,3 % | 1,039 |
| Modelo congelado el 1/1/2026 | 45,7 % | 1,055 |
| Referencia histórica | 42,7 % | 1,081 |
| Referencia local | 42,7 % | no aplica |

- **En aciertos la ventaja es chica:** 2,5 puntos, con un error estándar de 2,0. En los 225 partidos de la fase
  regular el modelo puede quedar abajo de "siempre gana el local" por azar.
- **En log-loss es más clara:** 0,041 por partido, con un error estándar de 0,012. Por eso es la medida principal,
  explicada en castellano llano.
- Actualizar cada semana mejora el log-loss en 0,016 (error estándar 0,008) y justifica R4.
- La config se eligió con 2025, pero el nivel 0+1 se eligió viendo también 2026 (ADR-013). El
  historial de 2027 será la primera medición del todo limpia.

## Los dos primeros partidos
| Partido | Pronóstico a los 90' (G/E/P) | Resultado | A los 90' | Campeón |
|---|---|---|---|---|
| River–Central, 12/12 | 38,5 / 32,7 / 28,8 | 0-0, River por penales | Falló | Acertó (55,7 %) |
| River–Belgrano, 19/12 | 48,1 / 31,2 / 20,7 | 4-0 ([Infobae](https://www.infobae.com/deportes/2026/12/19/river-plate-y-belgrano-disputaran-la-final-del-trofeo-de-campeones-en-cordoba-hora-tv-posibles-formaciones-y-lo-que-hay-que-saber/)) | Acertó | Acertó |

El 65,1 % de campeón que hoy muestra la web para River–Belgrano se mergeó 19:32, dos minutos después de la
hora programada (19:30). El valor previo comprobable es 67,3 %, mergeado 19:07 ([PR 23](https://github.com/giuliano-z/horizonte-de-gol/pull/23)).
Se muestra ese; las probabilidades a los 90' no cambiaron entre las dos versiones.

## Fuera de alcance
- Reentrenar o cambiar la config durante el torneo (siguiente escalón).
- Libertadores, Champions, selecciones y F1. Resultados en vivo. Cuotas de apuestas.
- Publicar solo en LinkedIn u otras redes.

## Plan de construcción 
1. Dataset de clubes: pasar a futbol-argentino-data (ADR-014) y volver a medir el modelo.
2. Dominio y CLI: pronóstico de tanda, puntaje y referencias. Fixture del Apertura versionado, cruzado contra dos fuentes.
3. Automatización: rama `registro` protegida y corrida diaria. Ensayo general en una rama de prueba con fechas de 2026.
4. Web: `/pronosticos` y destacados congelados.
5. Listo antes del jueves 21/01/2027, cuando se publica la fecha 1.

**Vuelta atrás:** apagar la corrida programada y revertir el PR de la web. El registro queda.

## Validación con el usuario
| Requisito | Qué prueba Giuliano | OK |
|---|---|---|
| R1, R12, R15 | El jueves 21/01 abre `/pronosticos`, ve los 15 partidos con su hora y sigue el enlace a GitHub | |
| R7, R8, R13 | Cuando la fuente publica la fecha 1, compara tres resultados y el acumulado | |
| N1, N2 | Relanza la corrida a mano: el archivo publicado no cambia | |
| R16, R17 | Abre los dos destacados y ve el pronóstico congelado con su resultado | |

## Límite conocido
Los marcadores de playoffs con alargue entran al entrenamiento con los goles de los 120 minutos: son pocos (9 de los
10 marcadores distintos entre las dos fuentes desde 2019) y el rendimiento de 2026 no empeoró.

## Dudas abiertas
- El dataset todavía no incluye los torneos de 2027 (su autor lo tiene anotado como pendiente). Si no están el
  25/01, se usan los planes B y C del ADR-014.
