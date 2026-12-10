"""ConfiguracionPipeline - dataclass plano del dominio. RNF-005, ADR-002, ADR-003.

infrastructure/config/loader.py parsea el YAML (Pydantic) y construye esta
clase. El dominio no importa Pydantic (ADR-001).
"""

from collections.abc import Mapping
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
    n_forma: int = 5
    """Ultimos N partidos para la forma reciente (RF-005)."""
    m_h2h: int = 10
    """Ultimos M enfrentamientos directos (RF-006)."""
    min_h2h: int = 3
    """Con menos enfrentamientos, el H2H no aporta (RF-006)."""
    techo_descanso_dias: int = 7
    """La ventaja de descanso crece hasta esta diferencia de dias (RF-007)."""
    tope_descanso_dias: int = 10
    """Mas descanso que esto cuenta igual: 30 o 120 dias no son fatiga (ADR-008)."""
    coeficientes: Mapping[str, float] = field(default_factory=dict)
    """Override manual de los coeficientes calibrados, por factor (RF-005/006/007)."""
    ventana_calibracion_dias: int = 730
    """Partidos previos a la fecha de corte usados para calibrar coeficientes (ADR-008)."""
    bloque_refit_dias: int = 90
    """Cada cuantos dias se re-estima la base dentro de la ventana (ADR-008)."""

    def __post_init__(self) -> None:
        for nombre in ("n_forma", "m_h2h", "techo_descanso_dias", "tope_descanso_dias"):
            if getattr(self, nombre) < 1:
                raise ValueError(f"{nombre} debe ser >= 1")
        if self.min_h2h < 1 or self.min_h2h > self.m_h2h:
            raise ValueError("min_h2h debe estar entre 1 y m_h2h")
        if self.ventana_calibracion_dias < self.bloque_refit_dias or self.bloque_refit_dias < 1:
            raise ValueError("bloque_refit_dias debe estar entre 1 y ventana_calibracion_dias")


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
