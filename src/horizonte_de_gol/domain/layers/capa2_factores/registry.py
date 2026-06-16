"""Registry de factores de Capa 2. ADR-002 S3, RNF-005.

Los modulos forma.py/h2h.py/descanso.py/plantel.py se auto-registran via
@registrar_factor sobre la clase. __init__.py de este paquete importa cada
modulo explicitamente para poblar el registry (registro explicito, sin
descubrimiento dinamico - ver "Alternativas evaluadas" en ADR-002).
"""

from horizonte_de_gol.domain.interfaces import FactorCapa2

_REGISTRY: dict[str, type[FactorCapa2]] = {}


def registrar_factor(factor_cls: type[FactorCapa2]) -> type[FactorCapa2]:
    """Decorador de clase: registra un FactorCapa2 contra su atributo `nombre`."""
    nombre = factor_cls.nombre
    if nombre in _REGISTRY:
        raise ValueError(f"Factor '{nombre}' ya registrado")
    _REGISTRY[nombre] = factor_cls
    return factor_cls


def factores_disponibles() -> dict[str, type[FactorCapa2]]:
    """Todas las clases de factor registradas, indexadas por `nombre`."""
    return dict(_REGISTRY)
