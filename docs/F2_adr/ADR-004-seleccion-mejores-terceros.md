# ADR-004: Módulo de Selección de Clasificados con Mejores Terceros

**Estado:** Aceptado · enmendado por [ADR-009](ADR-009-montecarlo-vectorizado-llave-terceros.md) (el simulador comparte la función de orden en vez de recibir el engine inyectado)
**Fecha:** 2026-06-16
**Autor:** Giuliano Zulatto
**Relacionado con:** RF-010 (v1.1), RNF-003, RNF-005

---

## Contexto

El Mundial 2026 introduce un formato de 48 equipos (12 grupos de 4 equipos).
A diferencia del formato clásico de 32 equipos (8 grupos, solo clasifican 1ro y
2do), en este formato clasifican 32 de 48:

- 12 primeros (1 por grupo)
- 12 segundos (1 por grupo)
- 8 mejores terceros (de los 12 posibles)

La selección de los "8 mejores terceros de 12" no es trivial: requiere aplicar
múltiples criterios de desempate en orden estricto. En la versión original del
SRS (v1.0), RF-010 mencionaba "criterio configurado (ej. 1ro+2do+mejores
terceros)" sin detallar el algoritmo. Detectado al analizar el modelo de Opta
y el formato del torneo objetivo del MVP.

El `SimuladorGrupos` (RF-010) ejecuta 100.000 simulaciones: en cada una, los
12 equipos que quedan terceros en su grupo deben ser evaluados y los 8 mejores
seleccionados. El algoritmo debe ser:

1. **Correcto**: aplicar los criterios FIFA en el orden exacto.
2. **Determinista**: mismo seed → mismo resultado (RNF-003), incluyendo el
   sorteo si hay empate perfecto en todos los criterios anteriores.
3. **Configurable**: el orden de criterios y la cantidad de mejores terceros
   deben poder cambiarse vía JSON/YAML sin modificar código (RNF-005),
   para soportar otros formatos de torneo en el futuro.
4. **Rápido**: ejecutado 100.000 veces, no puede ser un cuello de botella.

---

## Decisión

Implementar un módulo `ClassificationEngine` en `domain/` con una entidad
`CriterioClasificacion` y un protocolo `ProtocoloSeleccionClasificados`.

La lógica de ordenamiento para mejores terceros usa `functools.cmp_to_key`
o una clave de ordenamiento compuesta, operando sobre una lista de
`PosicionGrupo`. Los criterios de desempate se aplican en el orden declarado
en el JSON/YAML del torneo. El sorteo final (si todos los criterios previos
quedan empatados) usa el `np.random.Generator` seeded de la simulación activa.

El `SimuladorGrupos` inyecta este módulo vía el `ProtocoloSeleccionClasificados`,
siguiendo el patrón Strategy de ADR-002. El módulo no sabe nada del
`SimuladorGrupos`; el simulador no sabe nada de la implementación concreta.

---

## Alternativas evaluadas

### Opción A: Hardcodear la lógica FIFA directamente en `SimuladorGrupos`
- **Pro:** más rápido de implementar en el corto plazo.
- **Contra:** viola RNF-005 (si se quiere usar el motor en otro torneo con
  criterios distintos, hay que modificar código). Viola SRP (el simulador
  mezcla responsabilidad de simulación con responsabilidad de clasificación).
  No testeable en aislamiento.
- **Descartada.**

### Opción B: Delegar toda la lógica al JSON/YAML (sin módulo en dominio)
- **Pro:** máxima flexibilidad de configuración.
- **Contra:** la lógica de ordenamiento debe ejecutarse 100k veces;
  interpretarla en runtime desde config es complejo y lento. Difícil de
  testear unitariamente. Un error en la config no es detectado hasta la
  simulación.
- **Descartada.**

### Opción C (ELEGIDA): Módulo de dominio con criterios configurables
- Lógica de clasificación encapsulada en `ClassificationEngine`.
- Los criterios (qué ordenar, en qué dirección, cuántos clasifican) vienen
  de `CriterioClasificacion`, construido desde el JSON/YAML al iniciar.
- El módulo es testeable unitariamente con fixtures sencillos.
- Extensible: agregar un nuevo criterio de desempate = agregar una entrada
  en el JSON/YAML + una rama en `ClassificationEngine`. Sin cambios en
  `SimuladorGrupos`.

---

## Consecuencias positivas

- RF-010 soporta el formato 48 equipos del Mundial 2026 correctamente.
- El algoritmo de selección de mejores terceros tiene tests unitarios propios
  (RNF-004), independientes del `SimuladorGrupos`.
- Extensible a Copa América, Champions, Liga de Naciones, etc., con distintos
  criterios, sin modificar el simulador.
- La reproducibilidad del sorteo (RNF-003) está garantizada por el RNG seeded
  inyectado.

---

## Consecuencias negativas / riesgos

- Un módulo adicional en `domain/` incrementa la superficie a testear.
- El JSON/YAML del torneo debe declarar explícitamente los criterios de
  desempate; un archivo mal configurado puede producir resultados incorrectos
  silenciosamente → mitigado por RNF-009 (validación de esquema).
- Riesgo de performance si el ordenamiento es O(n log n) sobre los 12 terceros
  en cada una de las 100k simulaciones: se estima despreciable (12 elementos).

---

## Estructura del módulo en dominio

```
src/
  domain/
    entities/
      posicion_grupo.py        ← PosicionGrupo, CriterioClasificacion,
                                  ResultadoClasificacion
    services/
      classification_engine.py ← implementación de ProtocoloSeleccionClasificados
    interfaces/
      protocolos.py            ← ProtocoloSeleccionClasificados (Protocol)
```

El `ClassificationEngine` se registra en el `Registry` siguiendo ADR-002.
El `SimuladorGrupos` lo recibe como dependencia inyectada.

---

## RNF impactados

| RNF | Impacto |
|-----|---------|
| RNF-003 (reproducibilidad) | El sorteo como desempate final usa el RNG seeded de la simulación activa. Mismo seed → mismo resultado. |
| RNF-004 (cobertura de tests) | `ClassificationEngine` tiene suite de tests unitarios con fixtures de casos edge: empate perfecto en todos los criterios, un solo tercero, todos los terceros con mismo puntaje. |
| RNF-005 (modularidad) | Criterios de desempate y cantidad de mejores terceros configurables vía JSON/YAML sin cambios de código. |
| RNF-009 (validación de esquema) | El esquema del JSON/YAML de torneo debe validar que `criterios_desempate` es una lista no vacía con valores del conjunto permitido. |
