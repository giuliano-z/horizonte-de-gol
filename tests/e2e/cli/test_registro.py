"""Ciclo completo del registro por la CLI, con git de verdad (RF-023 y RF-024)."""

import json
import os
import subprocess
from hashlib import sha256
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml
from typer.testing import CliRunner

from horizonte_de_gol.cli.main import app

TORNEO = "Primera Division - Apertura"
CLUBES = ["River Plate", "Boca Juniors", "Racing Club", "Huracán"]
FECHAS = {
    "fecha-01": ("2027-01-24", [("River Plate", "Boca Juniors"), ("Racing Club", "Huracán")]),
    "fecha-02": ("2027-01-31", [("Boca Juniors", "Racing Club"), ("Huracán", "River Plate")]),
}
JUEVES_1 = "2027-01-21T12:00:00-03:00"
JUEVES_2 = "2027-01-28T12:00:00-03:00"
CODIGO = "a" * 40
CORRIDA = "https://github.com/x/y/actions/runs/1"


def _fila(fecha: str, local: str, visitante: str, goles: tuple[int, int]) -> dict[str, object]:
    return {
        "date": fecha,
        "time": "17:00",
        "home_team": local,
        "away_team": visitante,
        "home_score": goles[0],
        "away_score": goles[1],
        "tournament": TORNEO,
        "phase": "zonas",
        "neutral": "false",
        "source": "https://es.wikipedia.org/wiki/X",
        "status": "",
    }


class Banco:
    """Fuente, calendario y registro en carpetas temporales."""

    def __init__(self, base: Path) -> None:
        self.raiz = base / "registro"
        self.origen = base / "fuente"
        self.calendarios = base / "calendarios"
        self.config = base / "clubes.yaml"
        for carpeta in (self.raiz, self.origen, self.calendarios):
            carpeta.mkdir()
        self.config.write_bytes(Path("config/clubes.yaml").read_bytes())
        self.filas = [
            _fila(f"2026-{mes:02d}-{dia:02d}", a, b, ((i + mes) % 3, mes % 2))
            for mes in range(2, 8)
            for i, (dia, a, b) in enumerate(
                (1 + 2 * i, a, b) for i, a in enumerate(CLUBES) for b in CLUBES if a != b
            )
        ]
        self.guardar_fuente()
        self.torneo: dict[str, Any] = {
            "id": "apertura-2027",
            "nombre": "Apertura 2027",
            "torneo_fuente": TORNEO,
            "desde": "2027-01-20",
            "hasta": "2027-12-31",
            "fuentes": ["https://www.afa.com.ar"],
            "config_sha256": sha256(self.config.read_bytes()).hexdigest(),
            "referencia_historica": {"local": 43, "empate": 31, "visitante": 26},
            "tandas": [
                {
                    "id": id_,
                    "nombre": id_,
                    "fecha": fecha,
                    "fase": "zonas",
                    "sede": "local",
                    "partidos": [list(p) for p in partidos],
                }
                for id_, (fecha, partidos) in FECHAS.items()
            ],
            "resultados": [],
            "excluidos": [],
        }
        self.guardar_calendario()
        self.git("init", "-q", "-b", "registro")

    def guardar_fuente(self) -> None:
        for anio in ("2026", "2027"):
            filas = [f for f in self.filas if str(f["date"]).startswith(anio)]
            if filas:
                pd.DataFrame(filas).to_csv(self.origen / f"partidos-{anio}.csv", index=False)

    def guardar_calendario(self) -> None:
        # Las fechas van sin comillas para que YAML las lea como fecha.
        texto = yaml.safe_dump(self.torneo, allow_unicode=True).replace("'20", "20")
        texto = "\n".join(
            linea.rstrip("'") if ": 20" in linea else linea for linea in texto.splitlines()
        )
        (self.calendarios / "apertura-2027.yaml").write_text(texto, encoding="utf-8")

    def git(self, *args: str, cuando: str = JUEVES_1) -> None:
        identidad = {
            f"GIT_{rol}_{campo}": valor
            for rol in ("AUTHOR", "COMMITTER")
            for campo, valor in (("NAME", "t"), ("EMAIL", "t@example.com"), ("DATE", cuando))
        }
        subprocess.run(
            ["git", "-c", "commit.gpgsign=false", *args],
            cwd=self.raiz,
            env=os.environ | identidad,
            check=True,
            capture_output=True,
        )

    def commit(self, cuando: str) -> None:
        self.git("add", "datos", "pronosticos", "historial.json")
        self.git("commit", "-q", "-m", "registro", cuando=cuando)

    def cli(self, comando: str, *args: str, codigo: int = 0) -> str:
        r = CliRunner().invoke(app, ["registro", comando, str(self.raiz), *args])
        assert r.exit_code == codigo, r.output
        return r.output

    def ingerir(self, *args: str, codigo: int = 0) -> str:
        return self.cli("ingerir", "--origen", str(self.origen), *args, codigo=codigo)

    def publicar(self, ahora: str, codigo: int = 0) -> str:
        return self.cli(
            "publicar",
            *("--codigo", CODIGO, "--corrida", CORRIDA, "--config", str(self.config)),
            *("--calendarios", str(self.calendarios), "--ahora", ahora),
            codigo=codigo,
        )

    def puntuar(self, ahora: str, codigo: int = 0) -> str:
        args = ("--calendarios", str(self.calendarios), "--ahora", ahora)
        return self.cli("puntuar", *args, codigo=codigo)

    def corrida(self, ahora: str) -> None:
        self.ingerir()
        self.publicar(ahora)
        self.puntuar(ahora)
        self.commit(ahora)

    def tanda(self, id_: str = "fecha-01") -> Path:
        return self.raiz / "pronosticos" / "apertura-2027" / f"{id_}.json"

    def historial(self) -> Any:
        return json.loads((self.raiz / "historial.json").read_text(encoding="utf-8"))


@pytest.fixture
def banco(tmp_path: Path) -> Banco:
    return Banco(tmp_path)


def test_dos_fechas_de_punta_a_punta(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    primera = json.loads(banco.tanda().read_text(encoding="utf-8"))
    assert (primera["numero"], primera["anterior"]) == (1, None)
    assert primera["publicado"] == "2027-01-21T15:00:00Z"
    assert primera["modelo"] == {
        "nivel": "0+1",
        "codigo": CODIGO,
        "config_sha256": banco.torneo["config_sha256"],
        "dataset_sha256": sha256((banco.raiz / "datos/argentina.csv").read_bytes()).hexdigest(),
        "corte": "2027-01-21",
        "datos_hasta": "2026-07-07",
        "corrida": CORRIDA,
    }
    assert banco.historial()["resumen"] is None

    huella_1 = sha256(banco.tanda().read_bytes()).hexdigest()
    banco.filas.append(_fila("2027-01-24", "River Plate", "Boca Juniors", (1, 0)))
    banco.guardar_fuente()
    banco.corrida(JUEVES_2)

    segunda = json.loads(banco.tanda("fecha-02").read_text(encoding="utf-8"))
    assert (segunda["numero"], segunda["anterior"]) == (2, huella_1)
    assert segunda["modelo"]["datos_hasta"] == "2027-01-24"
    assert "2 tandas verificadas" in banco.cli("verificar")
    historial = banco.historial()
    assert historial["resumen"]["n_partidos"] == 1
    fecha_1, fecha_2 = historial["torneos"][0]["tandas"]
    assert [p["estado"] for p in fecha_1["partidos"]] == ["puntuado", "pendiente"]
    assert (fecha_1["estado"], fecha_2["estado"]) == ("publicada", "publicada")


def test_repetir_la_corrida_no_cambia_nada(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    antes = {p: p.read_bytes() for p in banco.raiz.rglob("*.*") if ".git" not in p.parts}
    banco.ingerir()
    assert "No hay ninguna tanda" in banco.publicar("2027-01-22T12:00:00-03:00")
    banco.puntuar("2027-01-22T12:00:00-03:00")
    assert {p: p.read_bytes() for p in antes} == antes


def test_una_fuente_rota_o_recortada_conserva_los_datos(banco: Banco) -> None:
    banco.ingerir()
    dataset = banco.raiz / "datos/argentina.csv"
    antes = dataset.read_bytes()

    completas = banco.filas
    banco.filas = completas[:-1]
    banco.guardar_fuente()
    assert "trae 71 partidos y habia 72" in banco.ingerir(codigo=1)

    banco.filas = [*completas, _fila("2026-08-01", "Club Nuevo", "Boca Juniors", (1, 0))]
    banco.guardar_fuente()
    assert "Club Nuevo" in banco.ingerir(codigo=1)
    assert dataset.read_bytes() == antes
    assert "Tanda nueva" in banco.publicar(JUEVES_1)


def test_una_baja_legitima_se_acepta_con_su_total_exacto(banco: Banco) -> None:
    banco.ingerir()
    banco.filas = banco.filas[:-1]
    banco.guardar_fuente()
    banco.ingerir("--total-aceptado", "70", codigo=1)
    assert "71 partidos (-1 nuevos)" in banco.ingerir("--total-aceptado", "71")


def test_fuente_vacia_y_registro_sin_datos_son_errores_legibles(banco: Banco) -> None:
    (banco.origen / "partidos-2026.csv").write_text("", encoding="utf-8")
    assert "no se actualizan" in banco.ingerir(codigo=1)
    assert "primero hay que ingerir" in banco.publicar(JUEVES_1, codigo=1)


def test_no_publica_con_una_hora_anterior_a_la_ultima_tanda(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    assert "anterior a la ultima" in banco.publicar("2027-01-20T12:00:00-03:00", codigo=1)


def test_una_tanda_que_no_se_publico_a_tiempo_queda_asi(banco: Banco) -> None:
    banco.ingerir()
    assert "No hay ninguna tanda" in banco.publicar("2027-01-25T12:00:00-03:00")
    banco.puntuar("2027-01-25T12:00:00-03:00")
    estados = [t["estado"] for t in banco.historial()["torneos"][0]["tandas"]]
    assert estados == ["no_publicada", "por_publicar"]


def test_un_partido_con_resultado_al_publicar_queda_no_publicado(banco: Banco) -> None:
    banco.filas.append(_fila("2027-01-20", "River Plate", "Boca Juniors", (1, 0)))
    banco.guardar_fuente()
    banco.corrida(JUEVES_1)
    tanda = json.loads(banco.tanda().read_text(encoding="utf-8"))
    assert tanda["no_publicados"] == [["River Plate", "Boca Juniors"]]
    assert [p["local"] for p in tanda["partidos"]] == ["Racing Club"]


def test_la_config_no_puede_cambiar_durante_el_torneo(banco: Banco) -> None:
    banco.ingerir()
    banco.config.write_text(banco.config.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert "congelada" in banco.publicar(JUEVES_1, codigo=1)
    assert not banco.tanda().exists()


def test_avisa_si_a_los_siete_dias_no_hay_resultados(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    assert "Aviso" not in banco.puntuar("2027-01-31T12:00:00-03:00")
    assert "no hay ningun resultado" in banco.puntuar("2027-02-01T12:00:00-03:00")


def test_un_resultado_incoherente_se_puntua_lo_demas_y_termina_en_error(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    banco.filas += [
        _fila("2027-01-24", "Boca Juniors", "River Plate", (1, 0)),
        _fila("2027-01-24", "Racing Club", "Huracán", (1, 0)),
    ]
    banco.guardar_fuente()
    banco.ingerir()
    assert "cambiada la localia" in banco.puntuar("2027-01-25T12:00:00-03:00", codigo=1)
    assert banco.historial()["resumen"]["n_partidos"] == 1


def test_una_tanda_sin_calendario_es_un_error(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    banco.torneo["tandas"] = banco.torneo["tandas"][1:]
    banco.guardar_calendario()
    assert "sin calendario" in banco.puntuar(JUEVES_1, codigo=1)


def test_verificar_detecta_un_pronostico_cambiado(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    banco.corrida(JUEVES_2)
    original = banco.tanda().read_text(encoding="utf-8")
    numero = json.loads(original)["partidos"][0]["p_local"]

    banco.tanda().write_text(original.replace(str(numero), "0.9", 1), encoding="utf-8")
    assert "Error" in banco.cli("verificar", codigo=1)

    # Cambiado y vuelto a como estaba: la cadena cierra, pero el historial lo delata.
    banco.commit(JUEVES_2)
    banco.tanda().write_text(original, encoding="utf-8")
    banco.commit(JUEVES_2)
    assert "2 tandas" in banco.cli("verificar", "--sin-git")
    assert "modificados o borrados" in banco.cli("verificar", codigo=1)


def test_verificar_detecta_huecos_en_la_cadena(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    banco.corrida(JUEVES_2)
    banco.tanda().unlink()
    assert "huecos" in banco.cli("verificar", "--sin-git", codigo=1)
    assert "huecos" in banco.publicar("2027-01-29T12:00:00-03:00", codigo=1)


def test_verificar_detecta_archivos_ajenos_y_sin_commitear(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    copia = banco.tanda("otra")
    copia.write_bytes(banco.tanda().read_bytes())
    assert "dice ser" in banco.cli("verificar", codigo=1)
    copia.write_text("{}", encoding="utf-8")
    assert "esquema" in banco.cli("verificar", codigo=1)


def test_verificar_compara_la_hora_con_la_del_commit(banco: Banco) -> None:
    banco.ingerir()
    banco.publicar(JUEVES_1)
    banco.puntuar(JUEVES_1)
    assert "sin commitear" in banco.cli("verificar", codigo=1)
    banco.commit("2027-01-21T13:00:00-03:00")  # una hora despues de lo que dice el archivo
    assert "su commit" in banco.cli("verificar", codigo=1)


def test_verificar_detecta_una_tanda_agregada_con_fecha_falsa(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    lunes = "2027-02-01T12:00:00-03:00"
    banco.puntuar(lunes)
    banco.commit(lunes)
    banco.publicar(JUEVES_2)  # ya se jugo, pero dice ser del jueves
    banco.commit(JUEVES_2)
    assert "anterior al que los precede" in banco.cli("verificar", codigo=1)


def test_verificar_detecta_una_tanda_publicada_despues_de_su_fecha(banco: Banco) -> None:
    banco.corrida(JUEVES_1)
    texto = banco.tanda().read_text(encoding="utf-8")
    tarde = texto.replace("2027-01-21T15:00:00Z", "2027-01-25T03:00:00Z")
    banco.tanda().write_text(tarde, encoding="utf-8")
    assert "despues de su fecha" in banco.cli("verificar", "--sin-git", codigo=1)


def test_verificar_pide_un_repositorio_con_historial(banco: Banco, tmp_path: Path) -> None:
    banco.corrida(JUEVES_1)
    banco.corrida(JUEVES_2)
    origen = banco.raiz
    banco.raiz = tmp_path / "superficial"
    banco.raiz.mkdir()
    banco.git("clone", "-q", "--depth", "1", origen.as_uri(), ".")
    assert "historial completo" in banco.cli("verificar", codigo=1)


def test_ahora_exige_zona_horaria(banco: Banco) -> None:
    banco.ingerir()
    assert "ISO con zona" in banco.publicar("2027-01-21T12:00:00", codigo=1)
    assert "ISO con zona" in banco.publicar("ayer", codigo=1)
