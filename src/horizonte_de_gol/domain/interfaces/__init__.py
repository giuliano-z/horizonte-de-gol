"""Protocols del dominio (ADR-002). Structural typing - sin herencia obligatoria."""

from horizonte_de_gol.domain.interfaces.capa_predictiva import CapaPredictiva
from horizonte_de_gol.domain.interfaces.clasificacion import (
    ProtocoloSeleccionClasificados,
)
from horizonte_de_gol.domain.interfaces.estimador import Estimador
from horizonte_de_gol.domain.interfaces.factor_capa2 import FactorCapa2
from horizonte_de_gol.domain.interfaces.simulador_torneo import SimuladorTorneo

__all__ = [
    "CapaPredictiva",
    "Estimador",
    "FactorCapa2",
    "ProtocoloSeleccionClasificados",
    "SimuladorTorneo",
]
