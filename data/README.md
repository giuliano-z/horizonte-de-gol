# Datos

- `raw/`: datasets de entrada, versionados a propósito ([ADR-005](../docs/F2_adr/ADR-005-dataset-historico-offline.md)).
  - `international_results.csv`: resultados de selecciones desde 1872 (fuente: `results.csv` de martj42/international_results, renombrado; licencia CC0 1.0).
  - `shootouts.csv`: definiciones por penales (misma fuente y licencia).
  - `clubes/argentina.csv`: Liga Profesional y Copa de la Liga argentinas desde 2012, mismo
    esquema que `international_results.csv` más `time` (hora local), `phase` (`zonas` o
    `eliminacion`) y `source` (la página de Wikipedia de cada fila).
    **Licencia: [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es), no MIT.**
    Derivado de [futbol-argentino-data](https://github.com/rhinoah/futbol-argentino-data), de
    rhinoah, que lo arma desde Wikipedia en español. Cambios: solo Primera desde 2012, solo
    filas que salen de Wikipedia y de partidos completos, y columnas renombradas o descartadas
    ([ADR-014](../docs/F2_adr/ADR-014-fuentes-fixture-y-resultados.md)). Se regenera con
    `horizonte-de-gol datos importar-futbol-argentino <carpeta data/ de ese repo>`; esta copia
    sale del commit `6f4b90e`. Los goles incluyen el alargue.
  - `SHA256SUMS`: hashes que CI verifica. Si cambiás un CSV, regeneralos con `cd data/raw && sha256sum *.csv clubes/*.csv > SHA256SUMS`.
- `destacados.yaml`: partidos de clubes con página propia, cargados a mano con la fuente del dato (RF-020), con su resultado si ya se jugaron.
- `destacados_congelados/`: el pronóstico tal como se publicó antes de cada destacado, con el commit que lo calculó
  (RF-025). No se editan: el modelo actual daría otros números.
- `artifacts/`: artefactos entrenados (ratings, parámetros Dixon-Coles, coeficientes de Capa 2). No se versionan: se regeneran con la CLI.
