# Constitución — Horizonte de Gol

Principios que no se negocian. Cada uno se puede verificar: si no se puede comprobar, no es un principio.
*Cambiar un principio requiere un ADR.*

1. **El dominio no depende de nada externo.** `domain/` no importa `infrastructure/`, `cli/`, `web/`, Pydantic ni frameworks, y no lee ni escribe archivos. *Se verifica con:* test de arquitectura `tests/unit/test_arquitectura.py` (entra con el cierre de RF-002, que saca el I/O que hoy queda en `capa0_elo`) y revisión de cada PR.
2. **Ninguna degradación silenciosa.** Un error de dominio se informa con una excepción con mensaje específico; no se cambia un `raise` por un warning ni un parámetro obligatorio por uno opcional con default para que algo "ande". Si falta un artefacto o un parámetro calibrado, el sistema dice qué paso falta. *Se verifica con:* tests de "Comportamiento no deseado" en cada spec.
3. **Toda probabilidad es una distribución válida.** P(G)+P(E)+P(P) = 1 (±0,001), cada componente en [0, 1], y lo mismo para matrices de goles y probabilidades de torneo. *Se verifica con:* invariantes en `__post_init__` y tests de propiedades con Hypothesis.
4. **Mismo dato, misma config, mismo seed: mismo resultado.** No hay RNG global; cada simulación recibe su `numpy.random.Generator`. *Se verifica con:* tests que corren dos veces y comparan bit a bit (RNF-003).
5. **No se evalúa con datos del futuro.** Todo backtest separa entrenamiento y test por fecha, y los factores solo ven partidos anteriores al que predicen. *Se verifica con:* tests de leakage en el evaluador y en el constructor de contexto (RF-014).
6. **Nada entra a `main` sin CI en verde.** Ruff, mypy --strict, tests, cobertura de dominio ≥80 % y pip-audit sin vulnerabilidades conocidas. *Se verifica con:* el workflow `.github/workflows/ci.yml` en cada PR.
7. **Honestidad en lo que se muestra.** La web y los reportes muestran las métricas reales de acierto (también cuando son malas) y citan la fuente de los datos. Sin apuestas ni cuotas. *Se verifica con:* revisión de cada pantalla antes del deploy.
