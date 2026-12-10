"""E2E de RF-013 (pipeline correr) y RF-014 (backtest partidos / torneo)."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from horizonte_de_gol.cli.main import app

runner = CliRunner()
MUNDIAL = "data/torneos/mundial_2026.yaml"


@pytest.fixture(scope="module")
def artefactos(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Artefactos entrenados hasta el inicio del Mundial (una vez para todo el modulo)."""
    carpeta = tmp_path_factory.mktemp("artefactos")
    rutas = {"ratings": carpeta / "r.json", "dc": carpeta / "dc.json", "c2": carpeta / "c2.json"}
    corte = ["--fecha-corte", "2026-06-11"]
    pasos = [
        ["elo", "calcular", "--salida", str(rutas["ratings"]), *corte],
        ["elo", "calibrar", "--ratings", str(rutas["ratings"]), *corte],
        ["dixon-coles", "estimar", "--salida", str(rutas["dc"]), *corte],
        ["capa2", "calibrar", "--salida", str(rutas["c2"]), *corte],
    ]
    for paso in pasos:
        r = runner.invoke(app, paso)
        assert r.exit_code == 0, r.output
    return rutas


def _rutas(a: dict[str, Path]) -> list[str]:
    return ["--ratings", str(a["ratings"]), "--dixon-coles", str(a["dc"]), "--capa2", str(a["c2"])]


def test_elo_calcular_guarda_hasta_cuando_vio_datos(artefactos: dict[str, Path]) -> None:
    datos = json.loads(artefactos["ratings"].read_text(encoding="utf-8"))
    assert datos["datos_hasta"] == "2026-06-11"


def test_pipeline_correr(artefactos: dict[str, Path], tmp_path: Path) -> None:
    """RF-013: cada partido con P que suma 1, marcador y desglose; y el resumen del torneo."""
    salida = tmp_path / "pipeline.json"
    r = runner.invoke(
        app,
        [
            "pipeline",
            "correr",
            MUNDIAL,
            "--n",
            "2000",
            "--salida",
            str(salida),
            *_rutas(artefactos),
        ],
    )
    assert r.exit_code == 0, r.output
    datos = json.loads(r.stdout)
    assert datos == json.loads(salida.read_text(encoding="utf-8"))
    assert len(datos["partidos"]) == 72
    for partido in datos["partidos"]:
        total = partido["p_local"] + partido["p_empate"] + partido["p_visitante"]
        assert total == pytest.approx(1.0, abs=0.002)
        assert set(partido["desglose"]) == {"forma", "h2h", "descanso"}
        assert len(partido["marcador_mas_probable"]) == 2
    assert len(datos["resumen"]["equipos"]) == 48
    assert datos["avisos"] == []


def test_pipeline_sin_artefactos_dice_que_correr(tmp_path: Path) -> None:
    r = runner.invoke(app, ["pipeline", "correr", MUNDIAL, "--ratings", str(tmp_path / "no.json")])
    assert r.exit_code == 1
    assert "elo calcular" in r.stderr


def test_backtest_partidos(artefactos: dict[str, Path], tmp_path: Path) -> None:
    """RF-014: los niveles comparten test set y la Capa 2 no empeora a la referencia."""
    salida = tmp_path / "reporte.json"
    r = runner.invoke(
        app,
        [
            "backtest",
            "partidos",
            "--desde",
            "2026-06-11",
            "--competicion",
            "FIFA World Cup",
            "--salida",
            str(salida),
            *_rutas(artefactos),
        ],
    )
    assert r.exit_code == 0, r.output
    reporte = json.loads(r.stdout)
    assert reporte["test_set"]["n_partidos"] == 104
    modelos = {m["modelo"]: m for m in reporte["modelos"]}
    assert list(modelos) == ["uniforme", "capa0", "capa0+1", "capa0+1+2"]
    assert modelos["uniforme"]["log_loss"] == pytest.approx(1.0986, abs=1e-4)
    assert all(m["log_loss"] < 1.0 for k, m in modelos.items() if k != "uniforme")
    assert reporte["artefactos_hasta"] == {
        "elo": "2026-06-11",
        "dixon_coles": "2026-06-11",
        "capa2": "2026-06-11",
    }
    assert reporte["avisos"] == []
    assert json.loads(salida.read_text(encoding="utf-8")) == reporte


def test_backtest_partidos_con_fuga_avisa(artefactos: dict[str, Path]) -> None:
    r = runner.invoke(
        app,
        ["backtest", "partidos", "--desde", "2026-01-01", "--niveles", "0", *_rutas(artefactos)],
    )
    assert r.exit_code == 0, r.output
    avisos = json.loads(r.stdout)["avisos"]
    assert any(a.startswith("Elo se entreno") for a in avisos)
    assert "No es una prediccion previa honesta" in r.stderr


@pytest.mark.parametrize(
    ("args", "mensaje"),
    [
        (["--desde", "2026-06-11", "--niveles", "3"], "--niveles"),
        (["--desde", "2026-06-11", "--niveles", "a,b"], "--niveles"),
        (["--desde", "2026-06-11", "--hasta", "2026-06-01"], "--hasta"),
        (["--desde", "2026-06-11", "--competicion", "Copa Inexistente"], "No hay partidos"),
        (["--desde", "ayer"], "--desde"),
    ],
)
def test_backtest_partidos_errores(
    artefactos: dict[str, Path], args: list[str], mensaje: str
) -> None:
    r = runner.invoke(app, ["backtest", "partidos", *args, *_rutas(artefactos)])
    assert r.exit_code == 1
    assert mensaje in r.stderr


def test_backtest_torneo(artefactos: dict[str, Path]) -> None:
    """RF-014 nivel 0+1+2+3: el Monte Carlo contra el Mundial real."""
    r = runner.invoke(
        app,
        ["backtest", "torneo", MUNDIAL, "--niveles", "1,2", "--n", "3000", *_rutas(artefactos)],
    )
    assert r.exit_code == 0, r.output
    reporte = json.loads(r.stdout)
    assert reporte["real"] == {"campeon": "Spain", "final": ["Argentina", "Spain"]}
    assert [m["modelo"] for m in reporte["modelos"]] == ["capa0+1+3", "capa0+1+2+3"]
    for modelo in reporte["modelos"]:
        assert 0 < modelo["p_campeon_real"] < 1
        assert modelo["log_loss_campeon"] < modelo["log_loss_campeon_uniforme"]
        assert modelo["brier"]["p_campeon"] <= modelo["brier_referencia"]["p_campeon"]


def test_backtest_torneo_que_no_se_jugo_falla(artefactos: dict[str, Path], tmp_path: Path) -> None:
    texto = (
        Path(MUNDIAL)
        .read_text(encoding="utf-8")
        .replace("competicion: FIFA World Cup", "competicion: Copa Futura")
    )
    futuro = tmp_path / "futuro.yaml"
    futuro.write_text(texto, encoding="utf-8")
    r = runner.invoke(app, ["backtest", "torneo", str(futuro), "--n", "10", *_rutas(artefactos)])
    assert r.exit_code == 1
    assert "No se pudo reconstruir el torneo real" in r.stderr


def test_pipeline_usa_la_foto_del_inicio_del_torneo(artefactos: dict[str, Path]) -> None:
    """R2: un partido de la 3ra fecha se predice igual que si se jugara el dia inaugural."""
    r = runner.invoke(app, ["pipeline", "correr", MUNDIAL, "--n", "10", *_rutas(artefactos)])
    partido = next(
        p
        for p in json.loads(r.stdout)["partidos"]
        if {p["local"], p["visitante"]} == {"Panama", "England"}
    )
    assert partido["fecha"] == "2026-06-27"
    directo = runner.invoke(
        app,
        [
            "predecir",
            "completo",
            "--local",
            partido["local"],
            "--visitante",
            partido["visitante"],
            "--sede",
            partido["sede"],
            "--fecha",
            "2026-06-11",
            *_rutas(artefactos),
        ],
    )
    assert directo.exit_code == 0, directo.output
    esperado = json.loads(directo.stdout)
    for clave in ("p_local", "p_empate", "p_visitante"):
        assert partido[clave] == esperado[clave]


def test_ratings_sin_fecha_de_corte_avisa(artefactos: dict[str, Path], tmp_path: Path) -> None:
    """N2: un artefacto de ratings viejo no permite chequear fuga, y se dice."""
    datos = json.loads(artefactos["ratings"].read_text(encoding="utf-8"))
    del datos["datos_hasta"]
    viejo = tmp_path / "viejo.json"
    viejo.write_text(json.dumps(datos), encoding="utf-8")
    rutas = _rutas(artefactos)
    rutas[1] = str(viejo)
    r = runner.invoke(
        app, ["backtest", "partidos", "--desde", "2026-06-11", "--niveles", "0", *rutas]
    )
    assert r.exit_code == 0, r.output
    assert any("no dice hasta que fecha" in a for a in json.loads(r.stdout)["avisos"])


def test_backtest_torneo_avisa_campeones_imposibles(artefactos: dict[str, Path]) -> None:
    """N3: con 1 simulacion, 47 equipos quedan con P(campeon) = 0 exacta."""
    r = runner.invoke(
        app, ["backtest", "torneo", MUNDIAL, "--niveles", "1", "--n", "1", *_rutas(artefactos)]
    )
    assert r.exit_code == 0, r.output
    avisos = json.loads(r.stdout)["avisos"]
    assert sum("P(campeon) = 0 exacta" in a for a in avisos) == 47


@pytest.mark.parametrize(
    "comando",
    [
        ["backtest", "partidos", "--desde", "2026-06-11"],
        ["backtest", "torneo", MUNDIAL, "--n", "10"],
    ],
)
def test_backtest_sin_artefactos_dice_que_correr(comando: list[str], tmp_path: Path) -> None:
    """N6."""
    r = runner.invoke(app, [*comando, "--ratings", str(tmp_path / "no.json")])
    assert r.exit_code == 1
    assert "elo calcular" in r.stderr
