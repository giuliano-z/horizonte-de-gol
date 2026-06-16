"""Carga y validacion de configuracion (Pydantic + YAML). RNF-005/009, ADR-003 S4.

Vive enteramente fuera de domain/ (ADR-001): el dominio recibe un dataclass
plano (ConfiguracionPipeline), nunca un modelo Pydantic.
"""
