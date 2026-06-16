"""Registro explicito de factores de Capa 2 (ADR-002 S3, RNF-005).

Importar un modulo aqui es lo unico necesario para que un factor quede
disponible para el PipelineBuilder. Activarlo o no para una corrida es una
decision de configuracion (config/default.yaml: capa2_factores.activos), no
de codigo - agregar un factor nuevo al sistema = un archivo + una linea aca.
"""

from horizonte_de_gol.domain.layers.capa2_factores import (  # noqa: F401
    descanso,
    forma,
    h2h,
    plantel,
)
