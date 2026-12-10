"""Loader de config: la Capa 2 lee todos sus parametros del YAML (RNF-005)."""

from pathlib import Path

import pytest

from horizonte_de_gol.infrastructure.config.loader import cargar_configuracion


def test_default_yaml_tiene_los_parametros_de_capa2() -> None:
    cfg = cargar_configuracion(Path("config/default.yaml"))
    assert cfg.capa2.factores_activos == frozenset({"forma", "h2h", "descanso"})
    assert (cfg.capa2.n_forma, cfg.capa2.m_h2h, cfg.capa2.min_h2h) == (5, 10, 3)
    assert cfg.capa2.techo_descanso_dias == 7
    assert dict(cfg.capa2.coeficientes) == {}
    assert cfg.capa1.peso_minimo_partido == 0.01


def test_override_de_coeficientes(tmp_path: Path) -> None:
    ruta = tmp_path / "c.yaml"
    ruta.write_text("capa2_factores:\n  activos: [h2h]\n  coeficientes: {h2h: 0.25}\n")
    assert dict(cargar_configuracion(ruta).capa2.coeficientes) == {"h2h": 0.25}


def test_coeficiente_de_factor_desconocido_falla(tmp_path: Path) -> None:
    ruta = tmp_path / "c.yaml"
    ruta.write_text("capa2_factores:\n  coeficientes: {clima: 0.25}\n")
    with pytest.raises(ValueError, match="clima"):
        cargar_configuracion(ruta)
