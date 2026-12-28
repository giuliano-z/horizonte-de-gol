"""Middleware de seguridad de la web publica (RNF-013, ADR-011).

ASGI puro para que envuelva todo, incluso los errores: limita metodo, largo de URL,
Host y tasa por IP; agrega las cabeceras de seguridad y de cache; y deja un log de
acceso sin IP, sin query string y sin cabeceras.
"""

import logging
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("horizonte_de_gol.web.acceso")

LARGO_MAXIMO_URL = 2048
METODOS_PERMITIDOS = frozenset({"GET", "HEAD"})
RUTAS_SIN_LIMITE = frozenset({"/salud"})
PREFIJO_ESTATICOS = "/estaticos/"
"""CSS, fuentes y banderas: una pagina pide muchos, asi que tienen un cupo propio."""
CSP = (
    "default-src 'self'; script-src 'none'; style-src 'self'; img-src 'self' data:; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
CABECERAS_FIJAS: tuple[tuple[bytes, bytes], ...] = (
    (b"content-security-policy", CSP.encode()),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"x-frame-options", b"DENY"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=(), interest-cohort=()"),
    (b"cross-origin-opener-policy", b"same-origin"),
)
HSTS = (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
CACHE_ESTATICOS = b"public, max-age=86400"
CACHE_PAGINAS = b"public, max-age=300"
CACHE_ERRORES = b"no-store"


class LimitadorDeTasa:
    """Ventana fija por IP, en memoria y con tabla acotada (descarta las IPs mas viejas).

    Con un solo worker (ADR-011) es exacto; con varios, cada uno cuenta por su lado.
    """

    def __init__(
        self,
        limite: int,
        ventana_segundos: float = 60.0,
        max_ips: int = 10_000,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        if limite <= 0 or ventana_segundos <= 0 or max_ips <= 0:
            raise ValueError("limite, ventana y max_ips tienen que ser positivos")
        self._limite = limite
        self._ventana = ventana_segundos
        self._max_ips = max_ips
        self._reloj = reloj
        self._conteos: OrderedDict[str, tuple[float, int]] = OrderedDict()

    def permitir(self, ip: str) -> bool:
        ahora = self._reloj()
        inicio, cuenta = self._conteos.pop(ip, (ahora, 0))
        if ahora - inicio >= self._ventana:
            inicio, cuenta = ahora, 0
        cuenta += 1
        self._conteos[ip] = (inicio, cuenta)
        while len(self._conteos) > self._max_ips:
            self._conteos.popitem(last=False)
        return cuenta <= self._limite


@dataclass(frozen=True)
class OpcionesSeguridad:
    hosts_permitidos: tuple[str, ...]
    proxy_de_confianza: bool
    limite_por_minuto: int
    limite_estaticos_por_minuto: int


def _cabecera(scope: Scope, nombre: bytes) -> str | None:
    for clave, valor in scope.get("headers", []):
        if clave == nombre:
            return bytes(valor).decode("latin-1")
    return None


def ip_cliente(scope: Scope, proxy_de_confianza: bool) -> str:
    """Detras de un proxy de confianza, X-Real-IP (el proxy pisa lo que mande el cliente);
    si no esta, la IP del socket. X-Forwarded-For no sirve: con la CDN de Railway adelante el
    ultimo salto es la CDN y todos los visitantes compartirian cupo; el primero lo elige el
    cliente (enmienda de ADR-011)."""
    if proxy_de_confianza:
        real = (_cabecera(scope, b"x-real-ip") or "").strip()
        if real:
            return real
    cliente = scope.get("client")
    return str(cliente[0]) if cliente else "desconocida"


def es_https(scope: Scope, proxy_de_confianza: bool) -> bool:
    if scope.get("scheme") == "https":
        return True
    return proxy_de_confianza and _cabecera(scope, b"x-forwarded-proto") == "https"


def _host_permitido(scope: Scope, hosts: tuple[str, ...]) -> bool:
    if "*" in hosts:
        return True
    host = (_cabecera(scope, b"host") or "").split(":")[0].lower()
    return host in hosts


_PAGINA_ERROR = (
    '<!doctype html><html lang="es"><head><meta charset="utf-8">'
    "<title>{titulo} · Horizonte de Gol</title></head><body><h1>{titulo}</h1>"
    '<p>{detalle}</p><p><a href="/">Volver al inicio</a></p></body></html>'
)
_ERRORES_MIDDLEWARE = {
    400: ("Pedido inválido", "El pedido no es válido para este sitio."),
    405: ("Método no permitido", "Este sitio es de solo lectura."),
    414: ("Dirección demasiado larga", "La dirección supera el largo permitido."),
    429: ("Demasiados pedidos", "Esperá un minuto y volvé a intentar."),
    500: ("Error interno", "Algo salió mal de nuestro lado. Probá de nuevo en un rato."),
}


class MiddlewareSeguridad:
    def __init__(self, app: ASGIApp, opciones: OpcionesSeguridad) -> None:
        self.app = app
        self.opciones = opciones
        self.limitador = LimitadorDeTasa(opciones.limite_por_minuto)
        self.limitador_estaticos = LimitadorDeTasa(opciones.limite_estaticos_por_minuto)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        inicio = time.perf_counter()
        https = es_https(scope, self.opciones.proxy_de_confianza)
        ruta: str = scope.get("path", "")
        estado = {"codigo": 500, "empezada": False}

        async def enviar(mensaje: Message) -> None:
            if mensaje["type"] == "http.response.start":
                estado["codigo"] = mensaje["status"]
                estado["empezada"] = True
                mensaje["headers"] = self._cabeceras(
                    list(mensaje.get("headers", [])), ruta, mensaje["status"], https
                )
            await send(mensaje)

        try:
            codigo = self._rechazo(scope, ruta)
            if codigo is not None:
                await self._error(codigo, enviar, scope)
            else:
                await self.app(scope, receive, enviar)
        except Exception:
            # El detalle queda en el log del servidor, nunca en la respuesta (RNF-013).
            logger.exception("error no controlado en %s %r", scope.get("method"), ruta)
            if not estado["empezada"]:
                await self._error(500, enviar, scope)
        finally:
            logger.info(
                "%s %r %s %.1fms",
                scope.get("method"),
                ruta,
                estado["codigo"],
                (time.perf_counter() - inicio) * 1000,
            )

    def _rechazo(self, scope: Scope, ruta: str) -> int | None:
        query = scope.get("query_string", b"")
        if len(ruta) + len(query) + 1 > LARGO_MAXIMO_URL:
            return 414
        if scope.get("method") not in METODOS_PERMITIDOS:
            return 405
        if not _host_permitido(scope, self.opciones.hosts_permitidos):
            return 400
        if ruta in RUTAS_SIN_LIMITE:
            return None
        es_estatico = ruta.startswith(PREFIJO_ESTATICOS)
        limitador = self.limitador_estaticos if es_estatico else self.limitador
        ip = ip_cliente(scope, self.opciones.proxy_de_confianza)
        return None if limitador.permitir(ip) else 429

    @staticmethod
    async def _error(codigo: int, enviar: Send, scope: Scope) -> None:
        titulo, detalle = _ERRORES_MIDDLEWARE[codigo]
        cuerpo = _PAGINA_ERROR.format(titulo=titulo, detalle=detalle).encode()
        cabeceras = [
            (b"content-type", b"text/html; charset=utf-8"),
            (b"content-length", str(len(cuerpo)).encode()),
        ]
        if codigo == 405:
            cabeceras.append((b"allow", b"GET, HEAD"))
        if codigo == 429:
            cabeceras.append((b"retry-after", b"60"))
        await enviar({"type": "http.response.start", "status": codigo, "headers": cabeceras})
        await enviar(
            {
                "type": "http.response.body",
                "body": b"" if scope.get("method") == "HEAD" else cuerpo,
            }
        )

    @staticmethod
    def _cabeceras(
        cabeceras: list[tuple[bytes, bytes]], ruta: str, codigo: int, https: bool
    ) -> list[tuple[bytes, bytes]]:
        nombres = {k.lower() for k, _ in cabeceras}
        nuevas = [c for c in CABECERAS_FIJAS if c[0] not in nombres]
        if https:
            nuevas.append(HSTS)
        if b"cache-control" not in nombres:
            if codigo >= 400:
                valor = CACHE_ERRORES
            elif ruta.startswith(PREFIJO_ESTATICOS):
                valor = CACHE_ESTATICOS
            else:
                valor = CACHE_PAGINAS
            nuevas.append((b"cache-control", valor))
        return cabeceras + nuevas
