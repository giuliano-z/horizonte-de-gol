"""RNF-013: middleware de seguridad de la web publica."""

import logging

import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient
from starlette.types import Scope

from horizonte_de_gol.web.seguridad import (
    CSP,
    LARGO_MAXIMO_URL,
    LimitadorDeTasa,
    MiddlewareSeguridad,
    OpcionesSeguridad,
    es_https,
    ip_cliente,
)


class Reloj:
    def __init__(self) -> None:
        self.ahora = 0.0

    def __call__(self) -> float:
        return self.ahora


def test_limitador_corta_al_pasar_el_limite_y_se_reinicia_con_la_ventana() -> None:
    reloj = Reloj()
    limitador = LimitadorDeTasa(2, ventana_segundos=60, reloj=reloj)
    assert limitador.permitir("1.1.1.1")
    assert limitador.permitir("1.1.1.1")
    assert not limitador.permitir("1.1.1.1")
    assert limitador.permitir("2.2.2.2")  # otra IP no comparte cupo
    reloj.ahora = 60.0
    assert limitador.permitir("1.1.1.1")


def test_limitador_acota_la_tabla_descartando_las_ips_mas_viejas() -> None:
    limitador = LimitadorDeTasa(1, max_ips=2, reloj=Reloj())
    assert limitador.permitir("a")
    assert limitador.permitir("b")
    assert limitador.permitir("c")  # descarta "a"
    assert limitador.permitir("a")  # "a" vuelve a empezar: la tabla no crece sin limite
    assert not limitador.permitir("c")


@pytest.mark.parametrize("valores", [(0, 60.0, 1), (1, 0.0, 1), (1, 60.0, 0)])
def test_limitador_rechaza_parametros_no_positivos(valores: tuple[int, float, int]) -> None:
    limite, ventana, max_ips = valores
    with pytest.raises(ValueError):
        LimitadorDeTasa(limite, ventana_segundos=ventana, max_ips=max_ips)


def _scope(cabeceras: dict[str, str], cliente: str = "10.0.0.1", esquema: str = "http") -> Scope:
    return {
        "type": "http",
        "scheme": esquema,
        "client": (cliente, 1234),
        "headers": [(k.encode(), v.encode()) for k, v in cabeceras.items()],
    }


def test_ip_cliente_sin_proxy_ignora_las_cabeceras() -> None:
    scope = _scope({"x-forwarded-for": "6.6.6.6", "x-real-ip": "7.7.7.7"})
    assert ip_cliente(scope, proxy_de_confianza=False) == "10.0.0.1"


def test_ip_cliente_con_proxy_usa_x_real_ip_y_no_x_forwarded_for() -> None:
    """Con una CDN delante, el ultimo salto de X-Forwarded-For es la CDN, no el visitante."""
    scope = _scope({"x-forwarded-for": "6.6.6.6, 152.233.23.193", "x-real-ip": "200.1.2.3"})
    assert ip_cliente(scope, proxy_de_confianza=True) == "200.1.2.3"


@pytest.mark.parametrize(
    "cabeceras", [{}, {"x-real-ip": " "}, {"x-forwarded-for": "6.6.6.6"}], ids=str
)
def test_ip_cliente_con_proxy_sin_x_real_ip_usa_el_socket(cabeceras: dict[str, str]) -> None:
    assert ip_cliente(_scope(cabeceras), proxy_de_confianza=True) == "10.0.0.1"


def test_dos_visitantes_detras_de_la_misma_cdn_no_comparten_cupo() -> None:
    cliente = _cliente(limite=1, proxy=True)
    cdn = {"x-forwarded-for": "152.233.23.193"}
    ana, beto = cdn | {"x-real-ip": "200.1.2.3"}, cdn | {"x-real-ip": "200.4.5.6"}
    assert [cliente.get("/", headers=ana).status_code for _ in range(2)] == [200, 429]
    assert cliente.get("/", headers=beto).status_code == 200


def test_es_https_solo_confia_en_x_forwarded_proto_detras_de_proxy() -> None:
    scope = _scope({"x-forwarded-proto": "https"})
    assert not es_https(scope, proxy_de_confianza=False)
    assert es_https(scope, proxy_de_confianza=True)
    assert es_https(_scope({}, esquema="https"), proxy_de_confianza=False)


async def _ok(request: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")


async def _falla(request: Request) -> PlainTextResponse:
    raise RuntimeError("detalle interno /ruta/secreta")


def _cliente(
    hosts: tuple[str, ...] = ("*",),
    limite: int = 100,
    limite_estaticos: int = 100,
    proxy: bool = False,
) -> TestClient:
    app = Starlette(
        routes=[
            Route("/", _ok, methods=["GET", "HEAD", "POST"]),
            Route("/salud", _ok),
            Route("/falla", _falla),
        ]
    )
    app.add_middleware(
        MiddlewareSeguridad,
        opciones=OpcionesSeguridad(
            hosts_permitidos=hosts,
            proxy_de_confianza=proxy,
            limite_por_minuto=limite,
            limite_estaticos_por_minuto=limite_estaticos,
        ),
    )
    return TestClient(app, raise_server_exceptions=False)


def test_agrega_cabeceras_de_seguridad_y_cache() -> None:
    r = _cliente().get("/")
    assert r.status_code == 200
    assert r.headers["content-security-policy"] == CSP
    assert "script-src 'none'" in CSP and "frame-ancestors 'none'" in CSP
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "public, max-age=300"
    assert "strict-transport-security" not in r.headers


def test_hsts_solo_bajo_https() -> None:
    r = _cliente(proxy=True).get("/", headers={"x-forwarded-proto": "https"})
    assert r.headers["strict-transport-security"].startswith("max-age=")


def test_solo_get_y_head() -> None:
    cliente = _cliente()
    assert cliente.head("/").status_code == 200
    r = cliente.post("/")
    assert r.status_code == 405
    assert r.headers["allow"] == "GET, HEAD"
    assert r.headers["cache-control"] == "no-store"


def test_url_demasiado_larga_da_414() -> None:
    assert _cliente().get("/?q=" + "x" * LARGO_MAXIMO_URL).status_code == 414


def test_host_fuera_de_la_lista_da_400() -> None:
    cliente = _cliente(hosts=("horizonte.example",))
    assert cliente.get("/", headers={"host": "otro.example"}).status_code == 400
    assert cliente.get("/", headers={"host": "horizonte.example:443"}).status_code == 200


def test_limite_de_tasa_da_429_y_salud_queda_exento() -> None:
    cliente = _cliente(limite=2)
    assert [cliente.get("/").status_code for _ in range(3)] == [200, 200, 429]
    assert cliente.get("/salud").status_code == 200
    r = cliente.get("/")
    assert r.status_code == 429
    assert r.headers["retry-after"] == "60"


def test_error_interno_es_generico_y_con_cabeceras(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR):
        r = _cliente().get("/falla")
    assert r.status_code == 500
    assert "secreta" not in r.text and "Traceback" not in r.text
    assert r.headers["content-security-policy"] == CSP
    assert "secreta" in caplog.text  # el detalle queda solo en el log del servidor


def test_log_de_acceso_sin_ip_ni_query(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="horizonte_de_gol.web.acceso"):
        _cliente().get("/?a=privado", headers={"x-forwarded-for": "6.6.6.6"})
    registro = caplog.text
    assert "GET '/' 200" in registro
    assert "privado" not in registro and "6.6.6.6" not in registro and "testclient" not in registro


def test_estaticos_tienen_un_cupo_aparte_del_de_las_paginas() -> None:
    cliente = _cliente(limite=1, limite_estaticos=3)
    # El archivo no existe en esta app minima: 404 es "paso el limite", 429 es "cortado".
    codigos = [cliente.get(f"/estaticos/estilo.css?v={i}").status_code for i in range(4)]
    assert codigos == [404, 404, 404, 429]  # variar la query no esquiva el cupo (SEG-2)
    assert cliente.get("/").status_code == 200  # agotar estaticos no bloquea las paginas
    assert cliente.get("/").status_code == 429
    assert cliente.get("/salud").status_code == 200


def test_paginas_agotadas_no_bloquean_los_estaticos() -> None:
    cliente = _cliente(limite=1, limite_estaticos=1)
    assert [cliente.get("/").status_code for _ in range(2)] == [200, 429]
    assert cliente.get("/estaticos/estilo.css").status_code == 404


def test_log_escapa_saltos_de_linea(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="horizonte_de_gol.web.acceso"):
        _cliente().get("/a%0aFALSO 200")
    assert all("FALSO" not in linea or "\\n" in linea for linea in caplog.text.splitlines())
