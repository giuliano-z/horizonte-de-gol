"""App FastAPI: rutas de solo lectura sobre un SnapshotWeb (SRS v1.2 §3.2, ADR-011).

`crear_app` recibe el snapshot ya construido (tests rapidos, sin I/O); `app_desde_entorno`
es la fabrica que usa uvicorn en produccion.
"""

import asyncio
import functools
import hashlib
import logging
import os
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from datetime import date, datetime
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup
from starlette.exceptions import HTTPException

from horizonte_de_gol.domain.pronosticos.puntaje import HORA_ARGENTINA
from horizonte_de_gol.infrastructure.persistence.historial_remoto import descargar_historial
from horizonte_de_gol.web.banderas import codigo_bandera
from horizonte_de_gol.web.clubes import (
    FUENTE_CLUBES,
    URL_FUENTE_CLUBES,
    SnapshotClubes,
    construir_clubes,
)
from horizonte_de_gol.web.configuracion import ConfiguracionWeb
from horizonte_de_gol.web.nombres import nombre_es
from horizonte_de_gol.web.pronosticos import (
    ETIQUETA_ESTADO,
    MINIMO_PARA_CONCLUIR,
    LectorHistorial,
    ahora_utc,
)
from horizonte_de_gol.web.seguridad import MiddlewareSeguridad, OpcionesSeguridad
from horizonte_de_gol.web.snapshot import (
    ANIOS_ACTIVA,
    ETIQUETA_NIVEL,
    FUENTE_DATOS,
    NIVELES,
    NOMBRE_NIVEL,
    NOMBRE_RONDA,
    SEDES,
    URL_FUENTE,
    SnapshotWeb,
    construir_snapshot,
)

AQUI = Path(__file__).parent
SLUG_RETRO = "mundial-2026"
FILTRO_PERMITIDO = re.compile(r"^(?:[^\W\d_]|[ .'\-]){0,40}$")
LARGO_MAXIMO_NOMBRE = 60

_MENSAJES = {
    400: ("Pedido inválido", "Revisá los datos: {detalle}"),
    404: ("No encontrado", "Esa página no existe."),
    405: ("Método no permitido", "Este sitio es de solo lectura."),
}


def _pct(valor: float, decimales: int = 1) -> str:
    """0.5523 -> '55,2 %' (castellano: coma decimal)."""
    return f"{valor * 100:.{decimales}f}".replace(".", ",") + "\u00a0%"


def _pp(valor: float) -> str:
    """Cambio en puntos porcentuales con signo: 0.0137 -> '+1,4 pp'."""
    texto = f"{valor * 100:+.1f}".replace(".", ",")
    return "0,0\u00a0pp" if texto in ("+0,0", "-0,0") else texto + "\u00a0pp"


def _num(valor: float, decimales: int = 2) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def _veces_en_100(valor: float) -> str:
    """0.385 -> 'unas 38 veces'; los extremos no se redondean a 0 o 100."""
    n = round(valor * 100)
    if n == 0:
        return "menos de una vez"
    if n == 100:
        return "más de 99 veces"
    return "una vez" if n == 1 else f"unas {n} veces"


def _bandera(nombre: str, clase: str = "bandera") -> Markup:
    """Imagen de la bandera (decorativa: el nombre va al lado), o nada si no tiene."""
    codigo = codigo_bandera(nombre)
    if codigo is None:
        return Markup("")
    return Markup(
        '<img class="{}" src="/estaticos/banderas/{}.svg" alt="" width="20" height="15" '
        'loading="lazy" decoding="async">'
    ).format(clase, codigo)


def _fecha(valor: date) -> str:
    return valor.strftime("%d/%m/%Y")


_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def _dia(valor: date) -> str:
    """date(2026, 12, 12) -> 'sábado 12/12'."""
    return f"{_DIAS[valor.weekday()]} {valor.day}/{valor.month}"


def _momento(valor: datetime) -> str:
    """Fecha y hora de Argentina: '21/01/2027 a las 11:37'."""
    return valor.astimezone(HORA_ARGENTINA).strftime("%d/%m/%Y a las %H:%M")


def _version_de(archivo: Path) -> str:
    """Huella corta del contenido: cambia el enlace cuando cambia el archivo, así ningún
    navegador mezcla HTML nuevo con un CSS viejo que tenía en caché."""
    return hashlib.sha256(archivo.read_bytes()).hexdigest()[:12]


def _plantillas(
    snapshot: SnapshotWeb, clubes: SnapshotClubes, url_repo: str | None
) -> Jinja2Templates:
    plantillas = Jinja2Templates(directory=str(AQUI / "plantillas"))
    entorno = plantillas.env
    entorno.autoescape = True
    entorno.filters.update(
        pct=_pct,
        pp=_pp,
        num=_num,
        fecha=_fecha,
        dia=_dia,
        momento=_momento,
        es=nombre_es,
        bandera=_bandera,
        veces_en_100=_veces_en_100,
    )
    entorno.globals.update(
        snapshot=snapshot,
        clubes=clubes,
        fuente_clubes=FUENTE_CLUBES,
        url_fuente_clubes=URL_FUENTE_CLUBES,
        url_repo=url_repo,
        fuente=FUENTE_DATOS,
        url_fuente=URL_FUENTE,
        nombre_nivel=NOMBRE_NIVEL,
        nombre_ronda=NOMBRE_RONDA,
        anios_activa=ANIOS_ACTIVA,
        etiqueta_estado=ETIQUETA_ESTADO,
        minimo_para_concluir=MINIMO_PARA_CONCLUIR,
        version_css=_version_de(AQUI / "estaticos" / "estilo.css"),
    )
    return plantillas


def crear_app(
    snapshot: SnapshotWeb,
    clubes: SnapshotClubes,
    seguridad: OpcionesSeguridad,
    lector: LectorHistorial,
    url_repo: str | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def vida(_: FastAPI) -> AsyncIterator[None]:
        # En segundo plano: si GitHub no responde, el sitio arranca igual (N10).
        tarea = asyncio.create_task(lector.mantener_al_dia())
        yield
        tarea.cancel()
        with suppress(asyncio.CancelledError):
            await tarea

    app = FastAPI(
        title="Horizonte de Gol",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        debug=False,
        lifespan=vida,
    )
    plantillas = _plantillas(snapshot, clubes, url_repo)
    # El snapshot es inmutable: la misma consulta no se recalcula (RNF-010).
    predecir = functools.lru_cache(maxsize=1024)(snapshot.predecir)

    def ruta(path: str) -> Callable[[Callable[..., Response]], Callable[..., Response]]:
        # FastAPI no agrega HEAD a las rutas GET (Starlette si): lo declaramos explicito.
        return app.api_route(path, methods=["GET", "HEAD"], response_class=HTMLResponse)

    def pagina(request: Request, nombre: str, codigo: int = 200, **contexto: object) -> Response:
        return plantillas.TemplateResponse(request, nombre, contexto, status_code=codigo)

    def error(request: Request, codigo: int, detalle: str = "") -> Response:
        titulo, mensaje = _MENSAJES.get(codigo, ("Error", "Algo salió mal."))
        return pagina(
            request,
            "error.html",
            codigo,
            titulo=titulo,
            mensaje=mensaje.format(detalle=detalle),
        )

    @app.exception_handler(HTTPException)
    async def _http(request: Request, exc: HTTPException) -> Response:
        return error(request, exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validacion(request: Request, exc: RequestValidationError) -> Response:
        # Sin eco de lo recibido (RNF-013).
        return error(request, 400, "algún parámetro no tiene un valor válido.")

    # La vitrina del inicio: los dos primeros del ranking en cancha neutral, calculada una vez.
    destacado = (
        predecir(snapshot.ranking[0].equipo, snapshot.ranking[1].equipo, "neutral")
        if len(snapshot.ranking) >= 2
        else None
    )

    @ruta("/")
    def inicio(request: Request) -> Response:
        return pagina(request, "inicio.html", retro=snapshot.retro[2], destacado=destacado)

    @ruta("/partido")
    def partido(
        request: Request,
        a: Annotated[str | None, Query(max_length=LARGO_MAXIMO_NOMBRE)] = None,
        b: Annotated[str | None, Query(max_length=LARGO_MAXIMO_NOMBRE)] = None,
        sede: Annotated[str, Query(max_length=10)] = "neutral",
    ) -> Response:
        if a is None and b is None:
            return pagina(request, "partido.html", vista=None, a=None, b=None, sede="neutral")
        if a is None or b is None or not (snapshot.conoce(a) and snapshot.conoce(b)):
            return error(request, 400, "elegí dos selecciones de la lista.")
        if a == b:
            return error(request, 400, "elegí dos selecciones distintas.")
        if sede not in SEDES:
            return error(request, 400, "la sede tiene que ser neutral o la de una de las dos.")
        vista = predecir(a, b, sede)
        return pagina(request, "partido.html", vista=vista, a=a, b=b, sede=sede)

    @ruta("/ranking")
    def ranking(
        request: Request, q: Annotated[str, Query(max_length=LARGO_MAXIMO_NOMBRE)] = ""
    ) -> Response:
        if not FILTRO_PERMITIDO.fullmatch(q):
            return error(request, 400, "el filtro admite hasta 40 letras, espacios y guiones.")
        buscado = q.strip().casefold()
        filas = [
            f
            for f in snapshot.ranking
            if not buscado
            or buscado in f.equipo.casefold()
            or buscado in nombre_es(f.equipo).casefold()
        ]
        return pagina(request, "ranking.html", filas=filas, q=q.strip())

    @ruta("/torneos")
    def torneos(request: Request) -> Response:
        return pagina(request, "torneos.html", slug=SLUG_RETRO)

    @ruta("/torneos/{slug}")
    def torneo(
        request: Request, slug: str, nivel: Annotated[str, Query(max_length=10)] = "2"
    ) -> Response:
        if slug != SLUG_RETRO or nivel not in {str(n) for n in NIVELES}:
            return error(request, 404)
        retro = snapshot.retro[int(nivel)]
        return pagina(request, "torneo.html", retro=retro, niveles=NIVELES, slug=slug)

    @ruta("/aciertos")
    def aciertos(request: Request) -> Response:
        return pagina(request, "aciertos.html", historial=snapshot.historial)

    @ruta("/como-funciona")
    def como_funciona(request: Request) -> Response:
        filas = [(NOMBRE_NIVEL[n], snapshot.backtest.de(ETIQUETA_NIVEL[n])) for n in NIVELES]
        return pagina(
            request,
            "como_funciona.html",
            filas=filas,
            uniforme=snapshot.backtest.de("uniforme"),
            backtest=snapshot.backtest,
        )

    @ruta("/clubes")
    def clubes_inicio(request: Request) -> Response:
        return pagina(request, "clubes.html")

    # R16: los que se publicaron a mano, con su resultado. No entran en el acumulado.
    previos = [d for d in clubes.destacados if d.congelado and d.destacado.resultado]

    @ruta("/pronosticos")
    def pronosticos(request: Request) -> Response:
        v = lector.vista()
        respuesta = pagina(request, "pronosticos.html", v=v, previos=previos)
        if v is None:
            # Recien arrancada: que la CDN no guarde el "no disponible".
            respuesta.headers["cache-control"] = "no-store"
        return respuesta

    @ruta("/clubes/{slug}")
    def clubes_destacado(request: Request, slug: str) -> Response:
        destacado = clubes.destacado(slug)
        if destacado is None:
            return error(request, 404)
        return pagina(request, "destacado.html", d=destacado)

    @app.api_route("/salud", methods=["GET", "HEAD"])
    def salud() -> JSONResponse:
        return JSONResponse({"estado": "ok"}, headers={"cache-control": "no-store"})

    app.mount("/estaticos", StaticFiles(directory=str(AQUI / "estaticos")), name="estaticos")
    app.add_middleware(MiddlewareSeguridad, opciones=seguridad)
    return app


def app_desde_entorno() -> FastAPI:
    """Fabrica para uvicorn (`--factory`). Si falta algo, no arranca (RF-019)."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    config = ConfiguracionWeb.desde_entorno(os.environ)
    snapshot = construir_snapshot(config)
    clubes = construir_clubes(config)
    return crear_app(
        snapshot,
        clubes,
        OpcionesSeguridad(
            hosts_permitidos=config.hosts_permitidos,
            proxy_de_confianza=config.proxy_de_confianza,
            limite_por_minuto=config.limite_por_minuto,
            limite_estaticos_por_minuto=config.limite_estaticos_por_minuto,
        ),
        lector=LectorHistorial(
            functools.partial(descargar_historial, config.url_historial), ahora_utc
        ),
        url_repo=config.url_repo,
    )
