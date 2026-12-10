"""Carga y validacion de config/*.yaml -> ConfiguracionPipeline. RNF-005/009, ADR-003 S4."""

from pathlib import Path

import yaml

from horizonte_de_gol.domain.entities import (
    ConfiguracionCapa0,
    ConfiguracionCapa1,
    ConfiguracionCapa2,
    ConfiguracionPipeline,
)
from horizonte_de_gol.infrastructure.config.schema import ConfiguracionPipelineSchema


def cargar_configuracion(path: Path) -> ConfiguracionPipeline:
    """Lee un YAML, lo valida con Pydantic (mensajes especificos, RNF-009) y lo
    mapea al dataclass plano del dominio (ConfiguracionPipeline, ADR-001)."""
    contenido = yaml.safe_load(path.read_text(encoding="utf-8"))
    pipeline_cfg = contenido.get("pipeline", {})

    schema = ConfiguracionPipelineSchema(
        **pipeline_cfg,
        capa0=contenido.get("capa0_elo", {}),
        capa1=contenido.get("capa1_dixon_coles", {}),
        capa2=contenido.get("capa2_factores", {}),
    )
    schema.capa2.validar()

    return ConfiguracionPipeline(
        nivel_maximo_capa=schema.nivel_maximo_capa,
        seed=schema.seed,
        n_simulaciones=schema.n_simulaciones,
        capa0=ConfiguracionCapa0(**schema.capa0.model_dump()),
        capa1=ConfiguracionCapa1(**schema.capa1.model_dump()),
        capa2=ConfiguracionCapa2(
            factores_activos=frozenset(schema.capa2.activos),
            **schema.capa2.model_dump(exclude={"activos"}),
        ),
    )
