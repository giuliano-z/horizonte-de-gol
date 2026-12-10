"""E2E: la CLI expone --help para la app principal y cada subcomando. RNF-007."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from horizonte_de_gol.cli.main import app

runner = CliRunner()  # stdout y stderr separados (click >= 8.2)


def test_help_general() -> None:
    resultado = runner.invoke(app, ["--help"])
    assert resultado.exit_code == 0


@pytest.mark.parametrize(
    "subcomando", ["elo", "dixon-coles", "predecir", "pipeline", "backtest", "simular"]
)
def test_help_subcomandos(subcomando: str) -> None:
    resultado = runner.invoke(app, [subcomando, "--help"])
    assert resultado.exit_code == 0


def test_elo_calibrar_help_muestra_descripcion_y_ejemplo() -> None:
    """RNF-007: --help muestra descripcion + ejemplo."""
    resultado = runner.invoke(app, ["elo", "calibrar", "--help"])
    assert resultado.exit_code == 0
    assert "Calibra" in resultado.stdout
    assert "Ejemplo" in resultado.stdout


def test_predecir_elo_help_muestra_descripcion_y_ejemplo() -> None:
    """RNF-007: --help muestra descripcion + ejemplo."""
    resultado = runner.invoke(app, ["predecir", "elo", "--help"])
    assert resultado.exit_code == 0
    assert "Predice" in resultado.stdout
    assert "Ejemplo" in resultado.stdout


def test_flujo_capa0_calcular_calibrar_predecir(tmp_path: Path) -> None:
    """RF-001 → RF-002 por CLI. Sin calibrar, predecir falla diciendo que correr (N1)."""
    ratings = tmp_path / "ratings.json"
    r = runner.invoke(app, ["elo", "calcular", "--salida", str(ratings)])
    assert r.exit_code == 0, r.output
    assert "Argentina" in r.stdout

    args_predecir = [
        "predecir",
        "elo",
        "--ratings",
        str(ratings),
        "--local",
        "Argentina",
        "--visitante",
        "Brazil",
        "--sede",
        "neutral",
    ]
    sin_d = runner.invoke(app, args_predecir)
    assert sin_d.exit_code == 1
    assert "elo calibrar" in sin_d.stderr

    r = runner.invoke(
        app, ["elo", "calibrar", "--ratings", str(ratings), "--fecha-corte", "2022-01-01"]
    )
    assert r.exit_code == 0, r.output
    assert 0.15 <= json.loads(r.stdout)["d_calibrado"] <= 0.50

    r = runner.invoke(app, args_predecir)
    assert r.exit_code == 0, r.output
    salida = json.loads(r.stdout)
    assert salida["p_local"] + salida["p_empate"] + salida["p_visitante"] == pytest.approx(
        1.0, abs=0.002
    )


def test_predecir_avisa_equipo_desconocido(tmp_path: Path) -> None:
    ratings = tmp_path / "ratings.json"
    ratings.write_text('{"d_calibrado": 0.3, "ratings": {"Argentina": 2000.0}}', encoding="utf-8")
    r = runner.invoke(
        app,
        [
            "predecir",
            "elo",
            "--ratings",
            str(ratings),
            "--local",
            "Argentina",
            "--visitante",
            "Atlantis",
        ],
    )
    assert r.exit_code == 0, r.output
    assert "Atlantis" in r.stderr
    assert "rating inicial" in r.stderr


def test_sede_invalida_falla_con_mensaje() -> None:
    r = runner.invoke(
        app, ["predecir", "elo", "--local", "A", "--visitante", "B", "--sede", "marte"]
    )
    assert r.exit_code == 1
    assert "--sede" in r.stderr


def test_calibrar_d_fuera_de_rango_no_toca_el_artefacto(tmp_path: Path) -> None:
    """N2 por CLI: si d sale del rango esperado, exit 1 y el JSON queda igual."""
    dataset = tmp_path / "empates.csv"
    filas = ["date,home_team,away_team,home_score,away_score,tournament,city,country,neutral"]
    filas += [
        f"{2000 + i // 300}-{1 + (i // 25) % 12:02d}-{1 + i % 25:02d},A,B,1,1,Friendly,X,Y,TRUE"
        for i in range(600)
    ]
    dataset.write_text("\n".join(filas), encoding="utf-8")
    ratings = tmp_path / "ratings.json"
    original = '{"d_calibrado": null, "ratings": {"A": 1500.0, "B": 1500.0}}'
    ratings.write_text(original, encoding="utf-8")

    r = runner.invoke(
        app,
        [
            "elo",
            "calibrar",
            "--ratings",
            str(ratings),
            "--dataset",
            str(dataset),
            "--fecha-corte",
            "2030-01-01",
        ],
    )
    assert r.exit_code == 1
    assert "fuera del rango esperado" in r.stderr
    assert ratings.read_text(encoding="utf-8") == original


def test_flujo_capa1_estimar_y_predecir(tmp_path: Path) -> None:
    """RF-003 → RF-004 por CLI con el dataset real (ADR-005)."""
    parametros = tmp_path / "dc.json"
    args_predecir = [
        "predecir",
        "dc",
        "--parametros",
        str(parametros),
        "--local",
        "Argentina",
        "--visitante",
        "Brazil",
        "--sede",
        "neutral",
    ]
    sin_estimar = runner.invoke(app, args_predecir)
    assert sin_estimar.exit_code == 1
    assert "dixon-coles estimar" in sin_estimar.stderr

    r = runner.invoke(
        app, ["dixon-coles", "estimar", "--fecha-corte", "2026-06-11", "--salida", str(parametros)]
    )
    assert r.exit_code == 0, r.output
    resumen = json.loads(r.stdout)
    assert resumen["n_equipos_estimados"] > 150
    assert -0.3 < resumen["rho"] < 0.1
    assert 0.0 < resumen["gamma"] < 0.6

    r = runner.invoke(app, args_predecir)
    assert r.exit_code == 0, r.output
    salida = json.loads(r.stdout)
    assert salida["p_local"] + salida["p_empate"] + salida["p_visitante"] == pytest.approx(
        1.0, abs=0.002
    )
    assert len(salida["matriz"]) == 9
    assert salida["baja_confianza"] is False


def test_predecir_dc_avisa_equipo_desconocido(tmp_path: Path) -> None:
    parametros = tmp_path / "dc.json"
    r = runner.invoke(
        app, ["dixon-coles", "estimar", "--fecha-corte", "2026-06-11", "--salida", str(parametros)]
    )
    assert r.exit_code == 0, r.output
    r = runner.invoke(
        app,
        [
            "predecir",
            "dc",
            "--parametros",
            str(parametros),
            "--local",
            "Argentina",
            "--visitante",
            "Atlantis",
        ],
    )
    assert r.exit_code == 0, r.output
    assert "Atlantis" in r.stderr
    assert json.loads(r.stdout)["baja_confianza"] is True


def test_dixon_coles_estimar_sin_partidos_previos_falla(tmp_path: Path) -> None:
    r = runner.invoke(
        app,
        [
            "dixon-coles",
            "estimar",
            "--fecha-corte",
            "1800-01-01",
            "--salida",
            str(tmp_path / "x.json"),
        ],
    )
    assert r.exit_code == 1
    assert "Training set vacio" in r.stderr
    assert not (tmp_path / "x.json").exists()


def test_flujo_capa2_calibrar_y_predecir_completo(tmp_path: Path) -> None:
    """RF-005..009 por CLI: calibrar coeficientes y predecir con desglose."""
    ratings, dc, c2 = tmp_path / "r.json", tmp_path / "dc.json", tmp_path / "c2.json"
    corte = ["--fecha-corte", "2026-06-11"]
    assert runner.invoke(app, ["elo", "calcular", "--salida", str(ratings), *corte]).exit_code == 0
    assert runner.invoke(app, ["elo", "calibrar", "--ratings", str(ratings), *corte]).exit_code == 0
    assert (
        runner.invoke(app, ["dixon-coles", "estimar", "--salida", str(dc), *corte]).exit_code == 0
    )
    args = [
        "predecir",
        "completo",
        "--local",
        "Spain",
        "--visitante",
        "Argentina",
        "--sede",
        "neutral",
        "--fecha",
        "2026-07-19",
        "--ratings",
        str(ratings),
        "--dixon-coles",
        str(dc),
        "--capa2",
        str(c2),
    ]
    sin_calibrar = runner.invoke(app, args)
    assert sin_calibrar.exit_code == 1
    assert "capa2 calibrar" in sin_calibrar.stderr

    r = runner.invoke(app, ["capa2", "calibrar", "--salida", str(c2), *corte])
    assert r.exit_code == 0, r.output
    resumen = json.loads(r.stdout)
    assert resumen["log_loss_final"] <= resumen["log_loss_base"]
    assert set(resumen["coeficientes"]) == {"forma", "h2h", "descanso"}

    r = runner.invoke(app, args)
    assert r.exit_code == 0, r.output
    salida = json.loads(r.stdout)
    assert set(salida["desglose"]) == {"forma", "h2h", "descanso"}
    assert salida["p_local"] + salida["p_empate"] + salida["p_visitante"] == pytest.approx(
        1.0, abs=0.002
    )

    nivel1 = runner.invoke(app, [*args, "--nivel", "1"])
    assert nivel1.exit_code == 0, nivel1.output
    assert "desglose" not in json.loads(nivel1.stdout)


def test_simular_torneo_mundial_2026(tmp_path: Path) -> None:
    """RF-010/011/012 por CLI: corre, es reproducible y avisa si hay fuga de datos."""
    ratings, dc = tmp_path / "r.json", tmp_path / "dc.json"
    corte = ["--fecha-corte", "2026-06-11"]
    assert runner.invoke(app, ["elo", "calcular", "--salida", str(ratings), *corte]).exit_code == 0
    assert runner.invoke(app, ["elo", "calibrar", "--ratings", str(ratings), *corte]).exit_code == 0
    assert (
        runner.invoke(app, ["dixon-coles", "estimar", "--salida", str(dc), *corte]).exit_code == 0
    )
    salida = tmp_path / "out" / "mundial.json"
    args = [
        "simular",
        "torneo",
        "data/torneos/mundial_2026.yaml",
        "--nivel",
        "1",
        "--n",
        "2000",
        "--seed",
        "7",
        "--ratings",
        str(ratings),
        "--dixon-coles",
        str(dc),
    ]
    r = runner.invoke(app, [*args, "--salida", str(salida)])
    assert r.exit_code == 0, r.output
    resultado = json.loads(r.stdout)
    assert resultado["n_simulaciones"] == 2000
    assert len(resultado["equipos"]) == 48
    assert sum(f["p_campeon"] for f in resultado["equipos"]) == pytest.approx(1.0, abs=0.01)
    assert json.loads(salida.read_text(encoding="utf-8")) == resultado
    assert "No es una prediccion previa" not in r.stderr

    otra = runner.invoke(app, args)
    assert json.loads(otra.stdout)["equipos"] == resultado["equipos"]

    por_clasificar = runner.invoke(app, [*args, "--ordenar-por", "p_clasifica"])
    columnas = [f["p_clasifica"] for f in json.loads(por_clasificar.stdout)["equipos"]]
    assert columnas == sorted(columnas, reverse=True)

    con_fuga = tmp_path / "dc_tarde.json"
    assert (
        runner.invoke(
            app,
            ["dixon-coles", "estimar", "--salida", str(con_fuga), "--fecha-corte", "2026-08-01"],
        ).exit_code
        == 0
    )
    r = runner.invoke(app, [*args[:-1], str(con_fuga), "--n", "100"])
    assert r.exit_code == 0, r.output
    assert "No es una prediccion previa honesta" in r.stderr

    # Nivel 0 decide G/E/P con Elo, pero el marcador y el alargue siguen necesitando DC.
    sin_dc = [*args[:-1], str(tmp_path / "no.json"), "--nivel", "0"]
    r = runner.invoke(app, sin_dc)
    assert r.exit_code == 1
    assert "dixon-coles estimar" in r.stderr


def test_simular_torneo_errores(tmp_path: Path) -> None:
    roto = tmp_path / "roto.yaml"
    roto.write_text("nombre: X\n", encoding="utf-8")
    r = runner.invoke(app, ["simular", "torneo", str(roto)])
    assert r.exit_code == 1
    assert "Torneo invalido" in r.stderr

    r = runner.invoke(
        app, ["simular", "torneo", "data/torneos/mundial_2026.yaml", "--ordenar-por", "goles"]
    )
    assert r.exit_code == 1
    assert "--ordenar-por" in r.stderr
