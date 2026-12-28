# Operar el registro de pronósticos

La corrida [`registro.yml`](../../.github/workflows/registro.yml) sale todos los días a las 11:37 de Argentina y también
a pedido (Actions → registro → Run workflow). Diseño en [ADR-015](../F2_adr/ADR-015-registro-inmutable-y-automatizacion.md).

| Situación | Qué hacer |
|---|---|
| La corrida falla en `verificar` | No publica nada. Un pronóstico cambió o la rama se tocó a mano: revisar `git log registro` |
| Falla `ingerir` | Los datos anteriores siguen y la fecha se publica igual. Si la fuente trae un club nuevo, sumarlo a `CLUBES` |
| La fuente perdió partidos y está bien | Por PR, poner el total nuevo en `TOTAL_ACEPTADO` de `registro.yml` |
| Partido suspendido, anulado o por escritorio | Por PR, sumarlo a `excluidos` en `data/pronosticos/<torneo>.yaml`, con motivo y fuente |
| Playoffs | Por PR, sumar la tanda antes del partido y, después, los 90 minutos en `resultados` |
| La fuente no carga el torneo | Plan B y C del [ADR-014](../F2_adr/ADR-014-fuentes-fixture-y-resultados.md) |
| Cambia la localía de un partido ya publicado | No se corrige: se excluye con su motivo |
| Apagar todo | Actions → registro → Disable workflow. La web muestra la última copia |

**Ensayar:** correr el workflow sobre cualquier rama que no sea `main`. Escribe en `registro-ensayo`, nunca en `registro`.

GitHub desactiva las corridas programadas de un repo público después de 60 días sin actividad: conviene mirar
Actions antes de cada torneo.

## Protección de la rama (una sola vez)
GitHub → Settings → Rules → Rulesets → New branch ruleset: nombre `proteger-registro`, Enforcement **Active**, sin
bypass, target **Include by pattern** `registro`, y marcar **Restrict deletions** y **Block force pushes**. Nada más: si se
exige PR o checks, la corrida no puede escribir.
