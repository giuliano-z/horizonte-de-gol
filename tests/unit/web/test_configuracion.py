"""Configuracion de la web por variables de entorno (ADR-011)."""

from pathlib import Path

import pytest

from horizonte_de_gol.web.configuracion import ConfiguracionInvalidaError, ConfiguracionWeb


def test_valores_por_defecto() -> None:
    c = ConfiguracionWeb.desde_entorno({})
    assert c.artefactos_actual == Path("data/artifacts/actual")
    assert c.artefactos_retro == Path("data/artifacts/retro")
    assert c.n_simulaciones == 100_000
    assert c.congelados == Path("data/destacados_congelados")
    assert c.hosts_permitidos == ("*",)
    assert not c.proxy_de_confianza
    assert c.limite_por_minuto == 60
    assert c.limite_estaticos_por_minuto == 300
    assert c.url_repo is None


def test_lee_variables_hdg() -> None:
    c = ConfiguracionWeb.desde_entorno(
        {
            "HDG_N_SIMULACIONES": "5000",
            "HDG_HOSTS": "a.example, b.example",
            "HDG_PROXY_DE_CONFIANZA": "1",
            "HDG_URL_REPO": "https://github.com/x/y",
            "HDG_LIMITE_POR_MINUTO": "20",
            "HDG_LIMITE_ESTATICOS_POR_MINUTO": "90",
        }
    )
    assert c.n_simulaciones == 5000
    assert c.hosts_permitidos == ("a.example", "b.example")
    assert c.proxy_de_confianza
    assert c.url_repo == "https://github.com/x/y"
    assert c.limite_por_minuto == 20
    assert c.limite_estaticos_por_minuto == 90


@pytest.mark.parametrize(
    "entorno",
    [
        {"HDG_N_SIMULACIONES": "mucho"},
        {"HDG_LIMITE_POR_MINUTO": "0"},
        {"HDG_LIMITE_ESTATICOS_POR_MINUTO": "0"},
        {"HDG_PROXY_DE_CONFIANZA": "si"},
        {"HDG_HOSTS": " , "},
        {"HDG_URL_REPO": "javascript:alert(1)"},
    ],
)
def test_rechaza_valores_invalidos(entorno: dict[str, str]) -> None:
    with pytest.raises(ConfiguracionInvalidaError):
        ConfiguracionWeb.desde_entorno(entorno)
