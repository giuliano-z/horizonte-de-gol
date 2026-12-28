"""Paginas de la web (RF-015 a RF-019) y seguridad de punta a punta (RNF-011, RNF-013)."""

import hashlib
import re
from dataclasses import replace
from urllib.parse import quote

import pytest
from starlette.testclient import TestClient

from horizonte_de_gol.domain.entities import Equipo
from horizonte_de_gol.web.app import AQUI, _pct, crear_app
from horizonte_de_gol.web.clubes import SnapshotClubes
from horizonte_de_gol.web.nombres import nombre_es
from horizonte_de_gol.web.pronosticos import LectorHistorial, ahora_utc
from horizonte_de_gol.web.seguridad import OpcionesSeguridad
from horizonte_de_gol.web.snapshot import SnapshotWeb
from tests.e2e.web.conftest import sin_registro

PAGINAS = [
    "/",
    "/partido",
    "/partido?a=Argentina&b=Brazil&sede=neutral",
    "/ranking",
    "/ranking?q=arg",
    "/torneos",
    "/torneos/mundial-2026",
    "/torneos/mundial-2026?nivel=0",
    "/aciertos",
    "/como-funciona",
    "/clubes",
    "/clubes/final-clausura-2026",
]


@pytest.mark.parametrize("url", PAGINAS)
def test_paginas_responden_html_sin_scripts(cliente: TestClient, url: str) -> None:
    """RNF-011: todo funciona sin JavaScript; RNF-013: CSP en toda respuesta."""
    r = cliente.get(url)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "<script" not in r.text
    assert " style=" not in r.text  # la CSP no permite estilos inline
    assert "script-src 'none'" in r.headers["content-security-policy"]
    assert "No es consejo de apuestas" in r.text
    assert "martj42/international_results" in r.text


@pytest.mark.parametrize("url", PAGINAS)
def test_head_responde_sin_cuerpo(cliente: TestClient, url: str) -> None:
    r = cliente.head(url)
    assert r.status_code == 200
    assert r.text == ""
    assert "script-src 'none'" in r.headers["content-security-policy"]


def test_partido_muestra_probabilidades_en_castellano(cliente: TestClient) -> None:
    """RF-015: porcentajes con coma, nombres en castellano, por nivel y por factor."""
    r = cliente.get("/partido", params={"a": "Argentina", "b": "Brazil", "sede": "a"})
    texto = r.text
    assert "Argentina vs Brasil" in texto
    assert "Argentina de local" in texto
    assert re.search(r"\d+,\d %", texto)
    for nivel in ("Elo", "Elo + Dixon-Coles", "Elo + Dixon-Coles + factores"):
        assert f">{nivel}<" in texto
    assert "Enfrentamientos previos" in texto
    assert "Modelo con datos hasta el 18/11/2026" in texto


def test_partido_avisa_pocos_datos(cliente: TestClient, snapshot: SnapshotWeb) -> None:
    flojas = [
        e
        for e in snapshot.equipos
        if (p := snapshot.modelo_actual.dixon_coles.equipos.get(Equipo(e))) is None
        or p.baja_confianza
    ]
    assert flojas
    r = cliente.get("/partido", params={"a": flojas[0], "b": "Brazil"})
    assert r.status_code == 200
    assert "Pocos datos recientes" in r.text


@pytest.mark.parametrize(
    "params",
    [
        {"a": "<script>alert(1)</script>", "b": "Brazil"},
        {"a": "Brazil", "b": "Brazil"},
        {"a": "Brazil", "b": "Chile", "sede": "luna"},
        {"a": "Brazil"},
        {"a": "x" * 61, "b": "Brazil"},
    ],
)
def test_partido_invalido_da_400_sin_eco(cliente: TestClient, params: dict[str, str]) -> None:
    r = cliente.get("/partido", params=params)
    assert r.status_code == 400
    assert "<script>alert" not in r.text and "luna" not in r.text
    assert r.headers["cache-control"] == "no-store"


def test_ranking_filtra_por_nombre_en_castellano_o_ingles(cliente: TestClient) -> None:
    castellano = cliente.get("/ranking", params={"q": "Brasil"}).text
    ingles = cliente.get("/ranking", params={"q": "brazil"}).text
    assert ">Brasil<" in castellano and ">Brasil<" in ingles
    assert ">Argentina<" not in castellano


@pytest.mark.parametrize("q", ["<b>", "a" * 41, "1=1", "drop;"])
def test_ranking_filtro_invalido_da_400(cliente: TestClient, q: str) -> None:
    r = cliente.get("/ranking", params={"q": q})
    assert r.status_code == 400
    assert q not in r.text


def test_ranking_sin_resultados(cliente: TestClient) -> None:
    assert "No hay selecciones con ese nombre" in cliente.get("/ranking?q=zzzz").text


def test_retro_muestra_campeon_y_final_reales(cliente: TestClient) -> None:
    """RF-017."""
    texto = cliente.get("/torneos/mundial-2026").text
    assert "Campeón real" in texto and "España" in texto
    assert "Argentina – España" in texto or "España – Argentina" in texto
    assert "2.000 simulaciones" in texto
    assert 'class="ronda-campeon"' in texto


@pytest.mark.parametrize(
    "url",
    ["/torneos/otro", "/torneos/mundial-2026?nivel=3", "/torneos/mundial-2026?nivel=100", "/nada"],
)
def test_404(cliente: TestClient, url: str) -> None:
    r = cliente.get(url)
    assert r.status_code == 404
    assert "Esa página no existe" in r.text


def test_aciertos_y_como_funciona_aclaran_que_es_fuera_de_muestra(
    cliente: TestClient, snapshot: SnapshotWeb
) -> None:
    """RF-018/019: el acierto que se muestra es de partidos que el modelo no vio."""
    h = snapshot.historial
    aciertos = cliente.get("/aciertos").text
    assert f"Acertamos {h.aciertos} de {h.n_partidos}" in aciertos
    assert "el modelo no vio ninguno de estos resultados" in aciertos
    como = cliente.get("/como-funciona").text
    assert "Al azar" in como and "11/06/2026" in como
    assert "https://github.com/ejemplo/horizonte-de-gol" in como


def test_sin_docs_ni_openapi_ni_post(cliente: TestClient) -> None:
    assert cliente.get("/docs").status_code == 404
    assert cliente.get("/openapi.json").status_code == 404
    assert cliente.post("/partido").status_code == 405


def test_salud_y_estaticos(cliente: TestClient) -> None:
    r = cliente.get("/salud")
    assert r.json() == {"estado": "ok"}
    assert r.headers["cache-control"] == "no-store"
    css = cliente.get("/estaticos/estilo.css")
    assert css.status_code == 200
    assert css.headers["cache-control"] == "public, max-age=86400"


@pytest.mark.parametrize("fuente", ["newsreader", "figtree", "chivo-mono"])
def test_tipografias_autoalojadas(cliente: TestClient, fuente: str) -> None:
    """RNF-013: las fuentes salen del propio sitio (la CSP no permite otro origen)."""
    css = cliente.get("/estaticos/estilo.css").text
    assert f'url("fuentes/{fuente}-latin.woff2")' in css
    r = cliente.get(f"/estaticos/fuentes/{fuente}-latin.woff2")
    assert r.status_code == 200
    assert r.headers["content-type"] == "font/woff2"
    assert r.content[:4] == b"wOF2"
    assert r.headers["cache-control"] == "public, max-age=86400"


def test_licencia_de_las_tipografias_publicada(cliente: TestClient) -> None:
    """Las tres tipografías son SIL OFL 1.1: la licencia viaja con los archivos."""
    r = cliente.get("/estaticos/fuentes/LICENCIAS.txt")
    assert r.status_code == 200
    assert "SIL OPEN FONT LICENSE Version 1.1" in r.text
    for autor in ("Newsreader", "Figtree", "Chivo"):
        assert f"The {autor} Project Authors" in r.text


def test_inicio_muestra_a_los_dos_primeros_del_ranking(
    app_sin_proximo: TestClient, snapshot: SnapshotWeb
) -> None:
    """Sin un destacado por jugarse, la vitrina es el 1.º contra el 2.º del ranking, en neutral."""
    cliente = app_sin_proximo
    primero, segundo = snapshot.ranking[0].equipo, snapshot.ranking[1].equipo
    vista = snapshot.predecir(primero, segundo, "neutral")
    texto = cliente.get("/").text
    assert "Los dos primeros del ranking" in texto
    sin_etiquetas = re.sub(r"<[^>]+>", "", texto)
    assert f"{nombre_es(primero)} vs {nombre_es(segundo)}" in sin_etiquetas
    etiqueta = (
        f'aria-label="{nombre_es(primero)} {_pct(vista.final.gana_a)}, '
        f'empate {_pct(vista.final.empate)}, {nombre_es(segundo)} {_pct(vista.final.gana_b)}"'
    )
    assert etiqueta in texto
    enlace = (
        f"/partido?a={quote(primero, safe='/')}&amp;b={quote(segundo, safe='/')}&amp;sede=neutral"
    )
    assert enlace in texto
    assert cliente.get(enlace.replace("&amp;", "&")).status_code == 200


def _cliente(snapshot: SnapshotWeb, clubes: SnapshotClubes) -> TestClient:
    seguridad = OpcionesSeguridad(
        hosts_permitidos=("*",),
        proxy_de_confianza=False,
        limite_por_minuto=10_000,
        limite_estaticos_por_minuto=10_000,
    )
    return TestClient(
        crear_app(snapshot, clubes, seguridad, LectorHistorial(sin_registro, ahora_utc))
    )


@pytest.fixture
def app_sin_proximo(snapshot: SnapshotWeb, clubes: SnapshotClubes) -> TestClient:
    return _cliente(snapshot, replace(clubes, destacados=()))


def test_inicio_muestra_el_proximo_destacado(
    snapshot: SnapshotWeb, clubes_por_jugar: SnapshotClubes
) -> None:
    """RF-020: si hay un destacado por jugarse, la vitrina es ese partido."""
    proximo = clubes_por_jugar.proximo
    assert proximo is not None and proximo.eliminacion is not None
    texto = _cliente(snapshot, clubes_por_jugar).get("/").text
    assert proximo.destacado.titulo in texto
    assert f"/clubes/{proximo.destacado.slug}" in texto
    assert _pct(proximo.eliminacion.pasa_a) in texto


def test_inicio_no_ofrece_como_proximo_un_destacado_ya_jugado(
    cliente: TestClient, clubes: SnapshotClubes
) -> None:
    assert clubes.proximo is None
    assert "Los dos primeros del ranking" in cliente.get("/").text


def test_ranking_muestra_banderas_servidas_por_la_app(cliente: TestClient) -> None:
    texto = cliente.get("/ranking?q=Argentina").text
    assert '<img class="bandera" src="/estaticos/banderas/ar.svg" alt=""' in texto
    r = cliente.get("/estaticos/banderas/ar.svg")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")


def test_partido_explica_las_probabilidades_en_ventanitas(cliente: TestClient) -> None:
    texto = cliente.get("/partido?a=Argentina&b=Brazil&sede=neutral").text
    assert 'role="tooltip">Gana Argentina:' in texto
    assert "Si este partido se jugara 100 veces, pasaría unas" in texto
    assert "<title>Gana Argentina:" in texto
    assert "¿Cómo se lee esto?" in texto
    assert '<img class="bandera bandera-grande" src="/estaticos/banderas/ar.svg"' in texto


def test_hoja_de_estilos_versionada_por_contenido(cliente: TestClient) -> None:
    """Un navegador con el CSS viejo en caché no debe ver la página nueva sin estilos (ventanitas
    abiertas en los encabezados): el enlace cambia cuando cambia el contenido del CSS."""
    css = (AQUI / "estaticos" / "estilo.css").read_bytes()
    version = hashlib.sha256(css).hexdigest()[:12]
    html = cliente.get("/clubes").text
    assert f'href="/estaticos/estilo.css?v={version}"' in html
    respuesta = cliente.get(f"/estaticos/estilo.css?v={version}")
    assert respuesta.status_code == 200
    assert respuesta.content == css
