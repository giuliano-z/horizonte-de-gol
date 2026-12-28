# Registro de pronósticos

Pronósticos de la liga argentina de [Horizonte de Gol](https://github.com/giuliano-z/horizonte-de-gol), publicados
antes de cada fecha y puntuados después. Esta rama la escribe una corrida diaria; no se edita a mano.

- `pronosticos/<torneo>/<fecha>.json`: los pronósticos de una fecha, a los 90 minutos. Un archivo publicado no se
  modifica. Trae la hora, el commit del modelo, la huella de los datos y la huella del archivo anterior.
- `historial.json`: pronóstico, resultado y puntaje de todo lo publicado. Se recalcula entero en cada corrida.
- `datos/argentina.csv`: resultados de Primera desde 2012, con los que se entrena y se puntúa.

## Comprobar que nada cambió
```bash
git clone https://github.com/giuliano-z/horizonte-de-gol
cd horizonte-de-gol && uv sync
git clone -b registro https://github.com/giuliano-z/horizonte-de-gol ../registro
uv run horizonte-de-gol registro verificar ../registro
```
Revisa que cada pronóstico tenga un solo commit, a la hora que dice el archivo, y que las huellas encadenen. El dueño
del repo podría reescribir la rama entera: es una garantía razonable para un proyecto personal, no una prueba ante terceros.

## Licencia
Los datos y los archivos de esta rama son [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es).
Los resultados derivan de [futbol-argentino-data](https://github.com/rhinoah/futbol-argentino-data), de rhinoah, que los
arma desde Wikipedia en español (la columna `source` dice de qué página sale cada partido). Cambios: solo Primera desde
2012, solo filas de Wikipedia y partidos completos, y columnas renombradas o descartadas. El código es MIT.

Proyecto personal, sin fines comerciales y sin apuestas.
