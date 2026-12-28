"""Descarga del historial con limites (RF-025, N10), contra un servidor local."""

import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from horizonte_de_gol.infrastructure.persistence import historial_remoto
from horizonte_de_gol.infrastructure.persistence.historial_remoto import (
    TAMANIO_MAXIMO,
    HistorialNoDisponibleError,
    descargar_historial,
)

VALIDO = b'{"esquema": 1, "resumen": null, "torneos": []}'


class _Servidor(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/redirige":
            self.send_response(302)
            self.send_header("location", "/ok")
            self.end_headers()
            return
        self.send_response(404 if self.path == "/falta" else 200)
        self.end_headers()
        if self.path == "/ok":
            self.wfile.write(VALIDO)
        elif self.path == "/invalido":
            self.wfile.write(VALIDO.replace(b"null", b'"secreto"'))
        elif self.path == "/grande":
            self.wfile.write(b" " * (TAMANIO_MAXIMO + 1))
        elif self.path == "/lento":
            for _ in range(20):
                self.wfile.write(b" ")
                self.wfile.flush()
                time.sleep(0.05)

    def log_message(self, format: str, *args: object) -> None: ...


@pytest.fixture(scope="module")
def servidor() -> Iterator[str]:
    http = ThreadingHTTPServer(("127.0.0.1", 0), _Servidor)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    http.server_close()


@pytest.fixture(autouse=True)
def _sin_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("no_proxy", "127.0.0.1")


def test_baja_y_valida(servidor: str) -> None:
    assert descargar_historial(f"{servidor}/ok").torneos == []


@pytest.mark.parametrize(
    ("ruta", "mensaje"),
    [("/redirige", "302"), ("/falta", "404"), ("/grande", "2 MB"), ("/invalido", "errores")],
)
def test_rechaza_lo_que_no_es_un_historial(servidor: str, ruta: str, mensaje: str) -> None:
    with pytest.raises(HistorialNoDisponibleError, match=mensaje) as e:
        descargar_historial(servidor + ruta)
    assert "secreto" not in str(e.value)


def test_corta_una_descarga_que_gotea(servidor: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(historial_remoto, "SEGUNDOS_MAXIMO", 0.3)
    with pytest.raises(HistorialNoDisponibleError, match="tarda demasiado"):
        descargar_historial(f"{servidor}/lento")


def test_sin_servidor() -> None:
    with pytest.raises(HistorialNoDisponibleError, match="no se pudo bajar"):
        descargar_historial("http://127.0.0.1:9/historial.json")
