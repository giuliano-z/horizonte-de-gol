# Seguridad

## Reportar una vulnerabilidad

Si encontrás una vulnerabilidad en el código o en la web publicada, **no abras un issue
público**. Usá el reporte privado de GitHub: pestaña *Security* → *Report a vulnerability*.

Es un proyecto personal: respondo en unos días y no hay recompensas por reporte.

## Qué cubre

- El código de este repositorio y la web pública (solo lectura, sin cuentas ni base de datos).
- No hay credenciales en el repo: la configuración del servidor vive en variables de entorno.

## Cómo está protegida la web

- HTML renderizado en el servidor, sin JavaScript, con CSP estricta, HSTS y `X-Frame-Options`.
- Solo `GET` y `HEAD`, lista de Hosts permitidos, URLs de hasta 2.048 caracteres y límite de
  pedidos por IP, con cupos separados para páginas y archivos estáticos.
- Entradas validadas contra listas cerradas; los errores no repiten lo que mandó el usuario.
- El contenedor corre sin root y no descarga nada al arrancar. Las imágenes base están
  fijadas por hash.
- CI corre `pip-audit` en cada cambio, las acciones de GitHub están fijadas por commit y
  Dependabot propone las actualizaciones.

Detalle: [SRS §5 y RNF-013](docs/F1_srs.md) y [ADR-011](docs/F2_adr/ADR-011-web-fastapi-ssr-snapshots.md).
