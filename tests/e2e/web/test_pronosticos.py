"""Pagina /pronosticos (RF-025: R12 a R16, N6, N9, N10)."""

import json
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from starlette.testclient import TestClient

from horizonte_de_gol.infrastructure.persistence.historial_remoto import HistorialNoDisponibleError
from horizonte_de_gol.infrastructure.persistence.historial_store import HistorialH
from horizonte_de_gol.web.app import crear_app
from horizonte_de_gol.web.clubes import SnapshotClubes
from horizonte_de_gol.web.pronosticos import LectorHistorial
from horizonte_de_gol.web.seguridad import OpcionesSeguridad
from horizonte_de_gol.web.snapshot import SnapshotWeb

REPO = "https://github.com/ejemplo/horizonte-de-gol"


def _partido(local: str, visitante: str, estado: str, **cambios: object) -> dict[str, Any]:
    return {
        "local": local,
        "visitante": visitante,
        "estado": estado,
        "pronostico": {
            "p_local": 0.61,
            "p_empate": 0.24,
            "p_visitante": 0.15,
            "goles_local": 1.5,
            "goles_visitante": 0.7,
            "marcador": [1, 0],
            "pocos_datos": [],
        },
        "resultado": None,
        "acierto": None,
        "exclusion": None,
    } | cambios


def _resultado(local: int, visitante: int) -> dict[str, Any]:
    return {
        "fecha": "2027-01-24",
        "goles_local": local,
        "goles_visitante": visitante,
        "detalle": None,
        "fuente": None,
    }


def _tanda(numero: int, fecha: str, estado: str, *partidos: dict[str, Any]) -> dict[str, Any]:
    publicada = estado == "publicada"
    return {
        "id": f"fecha-0{numero}",
        "nombre": f"Fecha {numero}",
        "fecha": fecha,
        "neutral": False,
        "estado": estado,
        "publicado": "2027-01-21T14:37:00Z" if publicada else None,
        "archivo": f"pronosticos/apertura-2027/fecha-0{numero}.json" if publicada else None,
        "datos_hasta": "2026-12-12" if publicada else None,
        "partidos": list(partidos),
    }


def _historial(n_partidos: int = 2) -> HistorialH:
    puntaje = {"aciertos": 1, "log_loss": 1.049, "brier": 0.63}
    return HistorialH.model_validate_json(
        HistorialH.model_validate(
            {
                "esquema": 1,
                "resumen": {
                    "n_partidos": n_partidos,
                    "modelo": puntaje,
                    "historica": puntaje | {"log_loss": 1.081},
                    "aciertos_local": 1,
                },
                "torneos": [
                    {
                        "id": "apertura-2027",
                        "nombre": "Torneo Apertura 2027",
                        "tandas": [
                            _tanda(
                                1,
                                "2027-01-24",
                                "publicada",
                                _partido(
                                    "River Plate",
                                    "Boca Juniors",
                                    "puntuado",
                                    resultado=_resultado(2, 0),
                                    acierto=True,
                                ),
                                _partido(
                                    "Racing Club",
                                    "Huracán",
                                    "puntuado",
                                    resultado=_resultado(0, 1),
                                    acierto=False,
                                ),
                                _partido("Tigre", "Platense", "sin_resultado"),
                                _partido("Lanús", "Banfield", "no_publicado", pronostico=None),
                                _partido(
                                    "Unión",
                                    "Belgrano",
                                    "excluido",
                                    exclusion={
                                        "motivo": "<b>por escritorio</b>",
                                        "fuente": "https://www.afa.com.ar/x",
                                    },
                                ),
                            ),
                            _tanda(2, "2027-01-31", "no_publicada"),
                            _tanda(3, "2027-02-07", "por_publicar"),
                        ],
                    }
                ],
            }
        ).model_dump_json()
    )


class _Fuente:
    def __init__(self) -> None:
        self.historial: HistorialH | None = _historial()

    def __call__(self) -> HistorialH:
        if self.historial is None:
            raise HistorialNoDisponibleError("caido")
        return self.historial


class _Sitio:
    def __init__(self, snapshot: SnapshotWeb, clubes: SnapshotClubes) -> None:
        self.fuente = _Fuente()
        self.ahora = datetime(2027, 2, 2, 15, tzinfo=UTC)
        self.lector = LectorHistorial(self.fuente, lambda: self.ahora)
        opciones = OpcionesSeguridad(("*",), False, 10_000, 10_000)
        self.app: FastAPI = crear_app(snapshot, clubes, opciones, self.lector, REPO)
        self.cliente = TestClient(self.app)

    def texto(self) -> str:
        r = self.cliente.get("/pronosticos")
        assert r.status_code == 200
        return " ".join(r.text.split())


@pytest.fixture
def sitio(snapshot: SnapshotWeb, clubes: SnapshotClubes) -> _Sitio:
    return _Sitio(snapshot, clubes)


def test_muestra_todo_lo_publicado_con_aciertos_y_errores(sitio: _Sitio) -> None:
    sitio.lector.actualizar()
    texto = sitio.texto()
    assert "River Plate – Boca Juniors" in texto
    assert '<span class="si">Sí</span>' in texto
    assert '<span class="no">No</span>' in texto
    assert "Publicado el 21/01/2027 a las 11:37" in texto
    assert f"{REPO}/blob/registro/pronosticos/apertura-2027/fecha-01.json" in texto
    assert "1 partido lleva más de siete días sin resultado" in texto
    assert "ya se había jugado al publicar" in texto
    assert "&lt;b&gt;por escritorio" in texto
    assert "No publicada: no salió antes" in texto
    assert "acertó 1 de 2" in texto


def test_la_proxima_dice_cuando_se_publica_y_no_se_repite_abajo(sitio: _Sitio) -> None:
    sitio.lector.actualizar()
    texto = sitio.texto()
    assert "se publican el jueves 4/2" in texto
    assert texto.count("Fecha 3") == 1
    sitio.ahora = datetime(2027, 1, 22, 15, tzinfo=UTC)
    texto = sitio.texto()
    antes, despues = texto.split("Cómo viene")
    assert "Fecha 1" in antes
    assert "Fecha 3" in antes  # la que sigue por publicar
    assert "Fechas anteriores" not in despues


def test_dos_fechas_publicadas_sin_jugar_van_las_dos_arriba(sitio: _Sitio) -> None:
    datos = _historial().model_dump(mode="json")
    primera, segunda, tercera = datos["torneos"][0]["tandas"]
    datos["torneos"][0]["tandas"] = [
        primera,
        primera | {"id": "fecha-02", "nombre": "Fecha 2", "fecha": "2027-01-26"},
        tercera,
    ]
    assert segunda["estado"] == "no_publicada"
    sitio.fuente.historial = HistorialH.model_validate_json(json.dumps(datos))
    sitio.ahora = datetime(2027, 1, 24, 15, tzinfo=UTC)
    sitio.lector.actualizar()
    antes, _ = sitio.texto().split("Cómo viene")
    assert antes.index("Fecha 1") < antes.index("Fecha 2") < antes.index("Fecha 3")


def test_una_publicacion_atrasada_no_promete_una_fecha_pasada(sitio: _Sitio) -> None:
    sitio.ahora = datetime(2027, 2, 6, 15, tzinfo=UTC)
    sitio.lector.actualizar()
    assert "se publican el sábado 6/2" in sitio.texto()


@pytest.mark.parametrize("campo", ["publicado", "archivo", "datos_hasta"])
def test_una_tanda_publicada_incompleta_no_es_una_copia_valida(campo: str) -> None:
    datos = _historial().model_dump(mode="json")
    datos["torneos"][0]["tandas"][0][campo] = None
    with pytest.raises(ValidationError, match="una tanda publicada lleva"):
        HistorialH.model_validate_json(json.dumps(datos))


@pytest.mark.parametrize(("n_partidos", "avisa"), [(99, True), (100, False)])
def test_avisa_si_hay_pocos_partidos(sitio: _Sitio, n_partidos: int, avisa: bool) -> None:
    sitio.fuente.historial = _historial(n_partidos)
    sitio.lector.actualizar()
    texto = sitio.texto()
    assert ("la diferencia puede ser suerte" in texto) is avisa
    assert "1,049" in texto
    assert "1,081" in texto


def test_sin_registro_no_se_cae_y_despues_usa_la_ultima_copia(sitio: _Sitio) -> None:
    sitio.fuente.historial = None
    sitio.lector.actualizar()
    assert "no está disponible" in sitio.texto()
    assert sitio.cliente.get("/pronosticos").headers["cache-control"] == "no-store"
    assert sitio.cliente.get("/clubes").status_code == 200

    sitio.fuente.historial = _historial()
    sitio.lector.actualizar()
    assert "No se pudo leer" not in sitio.texto()
    assert "max-age=300" in sitio.cliente.get("/pronosticos").headers["cache-control"]

    sitio.fuente.historial = None
    sitio.ahora = datetime(2027, 2, 3, 15, tzinfo=UTC)
    sitio.lector.actualizar()
    texto = sitio.texto()
    assert "Esta copia es del 02/02/2027 a las 12:00" in texto
    assert "River Plate – Boca Juniors" in texto


def test_los_destacados_a_mano_van_aparte(sitio: _Sitio) -> None:
    texto = sitio.texto()
    aparte = texto[texto.index("Antes del sistema automático") :]
    assert "/clubes/final-clausura-2026" in aparte
    assert "/clubes/trofeo-de-campeones-2026" in aparte
    assert aparte.count('class="si"') == 1
    assert aparte.count('class="no"') == 1


def test_un_visitante_no_dispara_descargas_y_el_arranque_si(sitio: _Sitio) -> None:
    sitio.texto()
    assert sitio.lector.vista() is None
    with TestClient(sitio.app) as cliente:  # corre el arranque y el apagado de la app
        for _ in range(200):
            if sitio.lector.vista() is not None:
                break
            cliente.get("/salud")
        assert "River Plate" in cliente.get("/pronosticos").text
