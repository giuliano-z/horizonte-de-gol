"""Equipo - entidad de dominio. RF-001."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Equipo:
    """Un equipo identificado por su nombre tal como aparece en los datasets."""

    nombre: str
