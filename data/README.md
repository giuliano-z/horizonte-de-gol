# Datos

- `raw/`: datasets de entrada, versionados a propósito ([ADR-005](../docs/F2_adr/ADR-005-dataset-historico-offline.md)).
  - `international_results.csv`: resultados de selecciones desde 1872 (fuente: `results.csv` de martj42/international_results, renombrado; licencia CC0 1.0).
  - `shootouts.csv`: definiciones por penales (misma fuente y licencia).
  - `SHA256SUMS`: hashes que CI verifica. Si cambiás un CSV, regeneralos con `cd data/raw && sha256sum *.csv > SHA256SUMS`.
- `artifacts/`: artefactos entrenados (ratings, parámetros Dixon-Coles, coeficientes de Capa 2). No se versionan: se regeneran con la CLI.
