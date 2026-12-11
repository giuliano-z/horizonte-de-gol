# Datos

- `raw/`: datasets de entrada, versionados a propósito ([ADR-005](../docs/F2_adr/ADR-005-dataset-historico-offline.md)).
  - `international_results.csv`: resultados de selecciones desde 1872 (fuente: `results.csv` de martj42/international_results, renombrado; licencia CC0 1.0).
  - `shootouts.csv`: definiciones por penales (misma fuente y licencia).
  - `clubes/argentina.csv`: Liga Profesional y Copa de la Liga argentinas desde 2012, mismo
    esquema que `international_results.csv`. Fuente: [football-data.co.uk](https://www.football-data.co.uk/argentina.php)
    (`new/ARG.csv`), importado con `horizonte-de-gol datos importar-football-data`. Solo
    resultados, sin cuotas; el sitio no publica licencia, se cita la fuente ([ADR-013](../docs/F2_adr/ADR-013-modelo-de-clubes.md)).
    La fuente no marca cancha neutral: todas las filas van con `neutral=False`, incluidas las
    finales de Copa de la Liga en cancha neutral.
  - `SHA256SUMS`: hashes que CI verifica. Si cambiás un CSV, regeneralos con `cd data/raw && sha256sum *.csv clubes/*.csv > SHA256SUMS`.
- `destacados.yaml`: partidos de clubes con página propia, cargados a mano con la fuente del dato (RF-020).
- `artifacts/`: artefactos entrenados (ratings, parámetros Dixon-Coles, coeficientes de Capa 2). No se versionan: se regeneran con la CLI.
