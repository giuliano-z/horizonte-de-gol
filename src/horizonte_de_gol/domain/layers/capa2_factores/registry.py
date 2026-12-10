"""Registry de factores de Capa 2. ADR-002 S3, RNF-005.

Los modulos forma.py/h2h.py/descanso.py/plantel.py se auto-registran via
@registrar_factor sobre la clase. __init__.py de este paquete importa cada
modulo explicitamente para poblar el registry (registro explicito, sin
descubrimiento dinamico - ver "Alternativas evaluadas" en ADR-002).

Lo que se registra es una fabrica: (configuracion de Capa 2, coeficiente) ->
factor. El coeficiente viene del artefacto calibrado o del override de la
config (ADR-008); el registry no conoce ninguno de los dos.
"""

from collections.abc import Callable
from typing import TypeVar

from horizonte_de_gol.domain.entities import ConfiguracionCapa2
from horizonte_de_gol.domain.interfaces import FactorCapa2

FabricaFactor = Callable[[ConfiguracionCapa2, float], FactorCapa2]

_REGISTRY: dict[str, FabricaFactor] = {}

F = TypeVar("F", bound=FabricaFactor)


def registrar_factor(nombre: str) -> Callable[[F], F]:
    """Decorador de clase: registra la fabrica de un FactorCapa2 con su nombre."""

    def _registrar(fabrica: F) -> F:
        if nombre in _REGISTRY:
            raise ValueError(f"Factor '{nombre}' ya registrado")
        _REGISTRY[nombre] = fabrica
        return fabrica

    return _registrar


def factores_disponibles() -> dict[str, FabricaFactor]:
    """Todas las fabricas de factor registradas, indexadas por nombre."""
    return dict(_REGISTRY)
