"""DeltaLogit - ajuste aditivo en espacio logit aportado por un factor de Capa 2.

RF-005/006/007/008/009.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DeltaLogit:
    """Ajuste (delta_w, delta_l) que un factor de Capa 2 suma sobre la base, en espacio logit."""

    nombre_factor: str
    delta_w: float
    delta_l: float
    aplicado: bool = True
    """False si el factor no pudo aplicarse (ej. RF-008 sin Transfermarkt configurado)."""
