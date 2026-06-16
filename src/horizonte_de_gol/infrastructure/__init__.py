"""Infraestructura: IO, persistencia y configuracion.

Depende del dominio, nunca al reves (ADR-001, Regla de Dependencia). Aca
viven Pydantic, PyYAML y el resto de lo que el dominio no puede importar.
"""
