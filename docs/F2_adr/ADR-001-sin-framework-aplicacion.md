# ADR-001: Sin framework de aplicación — el motor como librería Python + CLI

**Estado:** Propuesto (pendiente de confirmación al cierre de F2)
**Fecha:** 2026-06-15
**Proyecto:** Horizonte de Gol
**Fase:** F2 — Diseño de Arquitectura (GZSM v1.1)

---

## Contexto

- El MVP de Horizonte de Gol (SRS v1.0, F1) es un motor de predicción
  ejecutable **100% por CLI**, sin frontend, sin exposición de red, sin
  autenticación y sin API keys (§6 del SRS).
- El SRS describe explícitamente a Horizonte de Gol como "la base de un
  producto futuro", pero aclara que **el MVP se valida exclusivamente como
  motor predictivo**. El dashboard/producto final está fuera de alcance.
- El stack habitual de Giuliano (Django 5.2 + PostgreSQL + Docker + Railway)
  está optimizado para sistemas con persistencia relacional, autenticación
  y exposición HTTP — ninguno de esos requisitos existe en este MVP.
- GZSM Axioma 2 ("el desorden siempre te hace más lento... no existe lo
  limpiamos después") y Axioma 3 ("diferir decisiones es una virtud") apuntan
  en la misma dirección: introducir un framework de aplicación sin un caso de
  uso presente crea acoplamiento que después hay que desarmar.
- F2.1, Regla de Dependencia: las dependencias deben apuntar hacia el
  dominio. Un ORM dentro del dominio (Capas 0-3) invertiría esa regla.

## Decisión

El motor de Horizonte de Gol se construye como **un paquete Python
instalable** (`pyproject.toml`, layout `src/`), **sin ningún framework de
aplicación web** (ni Django ni FastAPI) en el MVP.

- La interfaz de usuario es exclusivamente un CLI (RF-013), implementado
  como entrypoint del paquete.
- El dominio (Capas 0-3, RF-001 a RF-012) no importa nada fuera de la
  stdlib + librerías de cómputo científico (numpy/scipy/pandas). Cero
  dependencias de frameworks de aplicación en `domain/`.
- Si en el futuro se desarrolla el dashboard mencionado en el SRS, ese
  trabajo ocurre en una **capa de presentación nueva** (a evaluar con su
  propio ADR cuando exista el caso de uso real) que **consume esta
  librería como dependencia** — no al revés. El motor no se reescribe para
  acomodar el framework.

## Alternativas evaluadas

**Django 5.2** (stack habitual de Giuliano) — descartado para el MVP.
Aporta ORM, admin panel y auth, ninguno usado por ningún RF Must Have.
Acoplaría el dominio al ORM (viola la Regla de Dependencia), agrega
dependencias a auditar sin beneficio (RNF-008), y su setup (DB,
migraciones, settings) contradice RNF-006 (instalación en ≤3 comandos sin
configuración manual). Se reevalúa en un ADR futuro si/cuando exista el
dashboard.

**FastAPI** — descartado por la misma razón de fondo: no hay endpoints que
servir en el MVP. Es la opción natural si en el futuro se construye el
dashboard (async I/O, tipado vía Pydantic — que ya elegimos para
configuración), pero eso pertenece a una fase/proyecto distinto.

**"Mini-framework" propio** (capa de orquestación custom) — descartado.
Agregaría complejidad sin necesidad; el patrón Registry + Strategy (ADR-002)
cubre la extensibilidad requerida por RNF-005 sin inventar un framework.

## Consecuencias positivas

- Cero acoplamiento entre el dominio y un framework: el dominio es Python +
  numpy/scipy/pandas, testeable sin levantar nada (sin DB, sin servidor).
- Superficie de dependencias mínima → pip-audit (RNF-008) más simple y
  rápido de mantener limpio.
- RNF-006 se cumple trivialmente: `pip install` + ejecutar CLI, sin DB, sin
  contenedores, sin variables de entorno hasta que F3 introduzca
  credenciales reales.
- El motor es reusable: puede importarse desde un futuro dashboard, un
  notebook de análisis o un script de backtesting, sin arrastrar Django.
- Alinea con Screaming Architecture: la estructura de carpetas grita "motor
  de predicción deportiva", no "proyecto Django".

## Consecuencias negativas / deuda aceptada

- Si el dashboard post-MVP necesita Django (por ejemplo por su admin panel
  para gestión de torneos), existirá una capa de traducción entre el motor
  (Python puro) y el ORM. Deuda aceptada conscientemente, evaluable con datos
  reales de uso (Ley de Lehman: cambio continuo).
- Sin Django no hay migraciones ni admin gratis para inspeccionar datos. La
  inspección de ratings Elo / parámetros Dixon-Coles depende de que los
  artefactos persistidos (ADR-003) sean legibles y de comandos CLI
  dedicados. Mitigado: RF-013 ya contempla output por consola/CSV/JSON.
- El proyecto usa un stack distinto al stack de día a día de Giuliano.
  Mitigado: numpy/scipy/pandas/pytest ya están en su caja de herramientas
  declarada.

## RNF impactados

| RNF | Impacto |
|---|---|
| RNF-005 (modularidad/configurabilidad) | Satisfecho — sin un framework que imponga su propia estructura, el patrón de capas/factores (ADR-002) queda libre de diseñarse en función exclusiva de RF-001 a RF-014. |
| RNF-006 (portabilidad) | Satisfecho — instalación mínima sin servicios externos. |
| RNF-008 (auditoría de dependencias) | Satisfecho — superficie de dependencias reducida. |
| RNF-004 (cobertura de tests ≥80% dominio) | Facilitado — dominio sin dependencias de framework es más fácil de testear unitariamente sin mocks pesados. |
