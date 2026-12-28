"""Descarga de `historial.json` desde la rama `registro` (RF-025, N10, ADR-015)."""

import time
import urllib.request
from email.message import Message
from http.client import HTTPException
from typing import IO

from pydantic import ValidationError

from horizonte_de_gol.infrastructure.persistence.historial_store import HistorialH

TAMANIO_MAXIMO = 2_000_000
SEGUNDOS_MAXIMO = 15.0
_BLOQUE = 65_536


class HistorialNoDisponibleError(RuntimeError):
    """El registro no respondio, redirigio, es demasiado grande o no respeta el esquema."""


class _SinRedirecciones(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: Message,
        newurl: str,
    ) -> None:
        return None  # urllib lo convierte en HTTPError


def descargar_historial(url: str) -> HistorialH:
    """Baja y valida el historial, con limite de tiempo y de tamanio.

    Raises:
        HistorialNoDisponibleError: ante cualquier falla de red, tamanio o esquema.
    """
    limite = time.monotonic() + SEGUNDOS_MAXIMO
    pedido = urllib.request.Request(url, headers={"User-Agent": "horizonte-de-gol"})
    crudo = bytearray()
    try:
        abridor = urllib.request.build_opener(_SinRedirecciones)
        with abridor.open(pedido, timeout=SEGUNDOS_MAXIMO) as respuesta:
            while bloque := respuesta.read1(_BLOQUE):
                crudo += bloque
                if len(crudo) > TAMANIO_MAXIMO:
                    raise HistorialNoDisponibleError("el historial supera 2 MB")
                if time.monotonic() > limite:
                    raise HistorialNoDisponibleError("el historial tarda demasiado en bajar")
        return HistorialH.model_validate_json(bytes(crudo))
    except ValidationError as e:
        # Sin el contenido recibido: va al log.
        raise HistorialNoDisponibleError(f"el historial tiene {e.error_count()} errores") from None
    except (OSError, HTTPException) as e:  # URLError, HTTPError y timeouts son OSError
        raise HistorialNoDisponibleError(f"no se pudo bajar el historial: {e}") from e
