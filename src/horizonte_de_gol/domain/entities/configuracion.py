"""ConfiguracionPipeline - dataclass plano del dominio. RNF-005, ADR-002, ADR-003.

infrastructure/config/loader.py parsea el YAML (Pydantic) y construye esta
clase. El dominio no importa Pydantic (ADR-001).
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ConfiguracionCapa0:
    rating_inicial: float = 1500.0
    k: float = 32.0
    ventaja_local: float = 100.0


@dataclass(frozen=True)
class ConfiguracionCapa1:
    xi: float = 0.0019
    min_partidos_para_estimacion: int = 5
    peso_minimo_partido: float = 0.01
    """Partidos con e^(-xi*t) menor a esto no entran al ajuste (ADR-007)."""
    sigma_prior: float = 1.0
    """Desvio del prior N(0, sigma^2) sobre alpha y beta (MAP, ADR-007)."""


@dataclass(frozen=True)
class ConfiguracionCapa2:
    factores_activos: frozenset[str] = field(default_factory=frozenset)
    """Subconjunto de {"forma", "h2h", "descanso", "plantel"} (RNF-005)."""


@dataclass(frozen=True)
class ConfiguracionPipeline:
    """Configuracion completa de una corrida del pipeline (ADR-002 S1).

    nivel_maximo_capa es ACUMULATIVO: 0, 1, 2 o 3 (RF-014).
    """

    nivel_maximo_capa: int = 3
    seed: int = 42
    n_simulaciones: int = 100_000
    capa0: ConfiguracionCapa0 = field(default_factory=ConfiguracionCapa0)
    capa1: ConfiguracionCapa1 = field(default_factory=ConfiguracionCapa1)
    capa2: ConfiguracionCapa2 = field(default_factory=ConfiguracionCapa2)

    def __post_init__(self) -> None:
        if not 0 <= self.nivel_maximo_capa <= 3:
            raise ValueError("nivel_maximo_capa debe estar entre 0 y 3")
