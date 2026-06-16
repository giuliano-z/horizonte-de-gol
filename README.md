# Horizonte de Gol

Motor de prediccion de resultados deportivos: ratings Elo, modelo Dixon-Coles
de goles, factores circunstanciales (forma, H2H, descanso, valor de plantel)
y simulacion Monte Carlo de torneos. CLI, sin frontend, sin API keys (MVP).

## Documentacion

- Requerimientos (F1): `docs/F1_srs.md`
- Decisiones de arquitectura (F2): `docs/F2_adr/`
  - ADR-001: sin framework de aplicacion
  - ADR-002: patron Protocol + Registry + Decorator para capas/factores
  - ADR-003: stack de computo, configuracion, CLI, persistencia y testing

## Instalacion

```bash
git clone <repo>
cd horizonte_de_gol
uv sync
```

Alternativa sin `uv`: `pip install -e ".[dev]"` (ajustar grupo dev en pyproject
si se usa pip puro).

## Uso

```bash
horizonte-de-gol --help
horizonte-de-gol elo calcular data/historico.csv
horizonte-de-gol pipeline correr data/fixture.json
```

## Estado

En construccion (F3). La estructura sigue ADR-002; los metodos marcados
`TODO RF-XXX` son el trabajo pendiente de F3, trazable a `docs/F1_srs.md`.

## Tests

```bash
uv run pytest
```
