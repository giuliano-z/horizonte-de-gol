"""Modelos Pydantic para validar config/*.yaml. RNF-005/009, ADR-003 S4."""

from typing import ClassVar

from pydantic import BaseModel, Field


class ConfiguracionCapa0Schema(BaseModel):
    rating_inicial: float = 1500.0
    k: float = 32.0
    ventaja_local: float = 100.0


class ConfiguracionCapa1Schema(BaseModel):
    xi: float = Field(0.0019, gt=0)
    min_partidos_para_estimacion: int = Field(5, ge=0)
    peso_minimo_partido: float = Field(0.01, gt=0, lt=1)
    sigma_prior: float = Field(1.0, gt=0)


class ConfiguracionCapa2Schema(BaseModel):
    activos: list[str] = Field(default_factory=list)
    n_forma: int = Field(5, ge=1)
    m_h2h: int = Field(10, ge=1)
    min_h2h: int = Field(3, ge=1)
    techo_descanso_dias: int = Field(7, ge=1)
    tope_descanso_dias: int = Field(10, ge=1)
    coeficientes: dict[str, float] = Field(default_factory=dict)
    ventana_calibracion_dias: int = Field(730, ge=1)
    bloque_refit_dias: int = Field(90, ge=1)

    FACTORES_VALIDOS: ClassVar[set[str]] = {"forma", "h2h", "descanso", "plantel"}

    def validar(self) -> None:
        invalidos = (set(self.activos) | set(self.coeficientes)) - self.FACTORES_VALIDOS
        if invalidos:
            raise ValueError(f"Factores de Capa 2 desconocidos: {sorted(invalidos)}")


class ConfiguracionPipelineSchema(BaseModel):
    nivel_maximo_capa: int = Field(3, ge=0, le=3)
    seed: int = 42
    n_simulaciones: int = Field(100_000, gt=0)
    capa0: ConfiguracionCapa0Schema = Field(default_factory=ConfiguracionCapa0Schema)
    capa1: ConfiguracionCapa1Schema = Field(default_factory=ConfiguracionCapa1Schema)
    capa2: ConfiguracionCapa2Schema = Field(default_factory=ConfiguracionCapa2Schema)
