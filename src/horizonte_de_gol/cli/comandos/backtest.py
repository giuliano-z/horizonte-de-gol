"""Comando `backtest` - RF-014 (evaluacion por capas), ADR-010.

`backtest partidos`: niveles 0, 0+1 y 0+1+2 sobre el mismo test set de partidos.
`backtest torneo`: nivel 0+1+2+3, el Monte Carlo contra lo que paso en un torneo.
"""

import json
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import pandas as pd
import typer

from horizonte_de_gol.cli._comun import (
    RUTA_CAPA2,
    RUTA_CONFIG,
    RUTA_DATASET,
    RUTA_DIXON_COLES,
    RUTA_RATINGS,
    exigir_archivo,
    parsear_fecha,
    salir_con_error,
)
from horizonte_de_gol.cli._modelo import ModeloCargado, avisos_de_fuga, cargar_modelo
from horizonte_de_gol.cli.comandos.simular import preparar_torneo, simular_nivel
from horizonte_de_gol.domain.backtesting.evaluador import evaluar
from horizonte_de_gol.domain.backtesting.torneo import evaluar_torneo, recorrido_real
from horizonte_de_gol.domain.entities import Equipo, Partido, TipoSede
from horizonte_de_gol.domain.layers.capa2_factores.historial import HistorialPartidos
from horizonte_de_gol.infrastructure.data_loaders.historico import (
    cargar_definiciones_por_penales,
    cargar_partidos_jugados,
)
from horizonte_de_gol.infrastructure.persistence.errores import ArtefactoNoDisponibleError

app = typer.Typer(help="Evalua el pipeline contra resultados reales por nivel de capas (RF-014).")

RUTA_PENALES = Path("data/raw/shootouts.csv")
ETIQUETAS = {0: "capa0", 1: "capa0+1", 2: "capa0+1+2"}


def _niveles(texto: str) -> list[int]:
    try:
        niveles = sorted({int(x) for x in texto.split(",") if x.strip()})
    except ValueError:
        salir_con_error(f"--niveles debe ser una lista como '0,1,2', recibido '{texto}'.")
    if not niveles or any(n not in ETIQUETAS for n in niveles):
        salir_con_error(f"--niveles admite 0, 1 y 2; recibido '{texto}'.")
    return niveles


def _cargar(niveles: list[int], **rutas: Path) -> ModeloCargado:
    try:
        return cargar_modelo(niveles, **rutas)
    except (ArtefactoNoDisponibleError, ValueError) as e:
        salir_con_error(str(e))


def _partidos(df: pd.DataFrame) -> list[Partido]:
    columnas = [
        "fecha",
        "equipo_local",
        "equipo_visitante",
        "tipo_sede",
        "goles_local",
        "goles_visitante",
    ]
    return [
        Partido(Equipo(str(loc)), Equipo(str(vis)), f, TipoSede(sede), int(gl), int(gv))
        for f, loc, vis, sede, gl, gv in df[columnas].itertuples(index=False, name=None)
    ]


def _metadata(modelo: ModeloCargado) -> dict[str, object]:
    capa2 = modelo.artefactos.capa2
    return {
        "generado": datetime.now(UTC).isoformat(timespec="seconds"),
        "version": version("horizonte-de-gol"),
        "artefactos_hasta": {
            "elo": modelo.ratings_hasta.isoformat() if modelo.ratings_hasta else None,
            "dixon_coles": modelo.dixon_coles.fecha_referencia.isoformat(),
            "capa2": capa2.fecha_corte.isoformat() if capa2 is not None else None,
        },
    }


def _emitir(reporte: dict[str, object], salida: Path | None) -> None:
    texto = json.dumps(reporte, indent=2, ensure_ascii=False)
    if salida is not None:
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text(texto + "\n", encoding="utf-8")
    sys.stdout.write(texto + "\n")


@app.command()
def partidos(
    desde: str = typer.Option(..., "--desde", help="Primer dia del test set (AAAA-MM-DD)."),
    hasta: str | None = typer.Option(
        None, "--hasta", help="Primer dia fuera del test set (por defecto, hasta el final)."
    ),
    competicion: str | None = typer.Option(
        None, "--competicion", help="Solo esta competicion del dataset, ej. 'FIFA World Cup'."
    ),
    niveles: str = typer.Option("0,1,2", "--niveles", help="Niveles a comparar."),
    salida: Path | None = typer.Option(None, "--salida", help="Guardar tambien el reporte."),
    dataset: Path = typer.Option(RUTA_DATASET, help="Historico con resultados."),
    ratings: Path = typer.Option(RUTA_RATINGS, help="Artefacto de Capa 0."),
    parametros_dc: Path = typer.Option(RUTA_DIXON_COLES, "--dixon-coles", help="Capa 1."),
    coeficientes: Path = typer.Option(RUTA_CAPA2, "--capa2", help="Artefacto de Capa 2."),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Accuracy, Brier y log-loss de cada nivel sobre los MISMOS partidos reales.

    Incluye la referencia "uniforme" (1/3 a cada resultado). Avisa si los
    artefactos se entrenaron con datos del test set (fuga).

    Ejemplo:

        horizonte-de-gol backtest partidos --desde 2026-06-11 --niveles 0,1,2
    """
    lista = _niveles(niveles)
    inicio = parsear_fecha(desde, "--desde")
    fin = parsear_fecha(hasta, "--hasta") if hasta is not None else None
    if fin is not None and fin <= inicio:
        salir_con_error("--hasta tiene que ser posterior a --desde.")
    exigir_archivo(dataset, "el dataset")
    modelo = _cargar(
        lista, config=config, ratings=ratings, dixon_coles=parametros_dc, capa2=coeficientes
    )
    jugados = cargar_partidos_jugados(dataset)
    filtro = jugados["fecha"] >= inicio
    if fin is not None:
        filtro &= jugados["fecha"] < fin
    if competicion is not None:
        filtro &= jugados["torneo"] == competicion
    test_set = _partidos(jugados[filtro])
    if not test_set:
        salir_con_error("No hay partidos jugados en ese rango (y competicion).")
    avisos = avisos_de_fuga(modelo, inicio)
    historial = HistorialPartidos(jugados, modelo.config.capa2)
    reporte = evaluar(
        test_set,
        {ETIQUETAS[n]: modelo.predictores[n] for n in lista},
        historial.contexto,
    )
    _emitir(
        {
            **_metadata(modelo),
            "test_set": {
                "desde": inicio.isoformat(),
                "hasta": fin.isoformat() if fin else None,
                "competicion": competicion,
                "n_partidos": reporte.n_partidos,
                "frecuencia_real": {k: round(v, 4) for k, v in reporte.frecuencia_real.items()},
            },
            "modelos": [
                {
                    "modelo": m.etiqueta,
                    "accuracy": round(m.accuracy, 4) if m.accuracy is not None else None,
                    "brier": round(m.brier, 4),
                    "log_loss": round(m.log_loss, 4),
                }
                for m in reporte.modelos
            ],
            "avisos": avisos,
        },
        salida,
    )


@app.command()
def torneo(
    definicion: Path = typer.Argument(..., help="YAML de un torneo ya jugado."),
    niveles: str = typer.Option("0,1,2", "--niveles", help="Niveles a comparar."),
    n: int | None = typer.Option(None, "--n", min=1, help="Simulaciones (default: config)."),
    seed: int | None = typer.Option(None, "--seed", help="Semilla (default: config)."),
    salida: Path | None = typer.Option(None, "--salida", help="Guardar tambien el reporte."),
    dataset: Path = typer.Option(RUTA_DATASET, help="Historico con resultados."),
    penales: Path = typer.Option(RUTA_PENALES, help="Definiciones por penales."),
    ratings: Path = typer.Option(RUTA_RATINGS, help="Artefacto de Capa 0."),
    parametros_dc: Path = typer.Option(RUTA_DIXON_COLES, "--dixon-coles", help="Capa 1."),
    coeficientes: Path = typer.Option(RUTA_CAPA2, "--capa2", help="Artefacto de Capa 2."),
    config: Path = typer.Option(RUTA_CONFIG, help="Archivo de configuracion."),
) -> None:
    """Nivel 0+1+2+3: el Monte Carlo de un torneo ya jugado contra lo que paso.

    Reporta la probabilidad y el puesto que le dio al campeon real, si la final
    real estuvo entre las mas probables, el Brier por ronda (con su referencia
    sin modelo) y los equipos con P(campeon) = 0 exacta (aviso de calibracion).

    Ejemplo:

        horizonte-de-gol backtest torneo data/torneos/mundial_2026.yaml --n 100000
    """
    lista = _niveles(niveles)
    exigir_archivo(penales, "el archivo de penales")
    torneo_def, modelo, avisos = preparar_torneo(
        definicion, lista, dataset, ratings, parametros_dc, coeficientes, config
    )
    jugados = cargar_partidos_jugados(dataset)
    fin_grupos = max(p.fecha for p in torneo_def.partidos_grupo)
    nombres = {e.nombre for e in torneo_def.equipos}
    llave_df = jugados[
        (jugados["torneo"] == torneo_def.competicion)
        & (jugados["fecha"] > fin_grupos)
        & jugados["equipo_local"].isin(nombres)
        & jugados["equipo_visitante"].isin(nombres)
    ]
    try:
        real = recorrido_real(
            torneo_def, _partidos(llave_df), cargar_definiciones_por_penales(penales)
        )
    except ValueError as e:
        salir_con_error(f"No se pudo reconstruir el torneo real: {e}")

    por_nivel = []
    n_sim = n if n is not None else modelo.config.n_simulaciones
    semilla = seed if seed is not None else modelo.config.seed
    for nivel in lista:
        resultado = simular_nivel(torneo_def, modelo, nivel, dataset, n_sim, semilla)
        ev = evaluar_torneo(resultado, real)
        for equipo in ev.sin_chance_de_campeon:
            avisos.append(
                f"Nivel {nivel}: {equipo.nombre} tiene P(campeon) = 0 exacta en "
                f"{n_sim} simulaciones (revisar calibracion)."
            )
        por_nivel.append(
            {
                "modelo": ETIQUETAS[nivel] + "+3",
                "p_campeon_real": round(ev.p_campeon_real, 4),
                "puesto_campeon_real": ev.puesto_campeon_real,
                "log_loss_campeon": round(ev.log_loss_campeon, 4),
                "log_loss_campeon_uniforme": round(ev.log_loss_campeon_uniforme, 4),
                "p_final_real": round(ev.p_final_real, 4) if ev.p_final_real is not None else None,
                "puesto_final_real": ev.puesto_final_real,
                "brier": {k: round(v, 4) for k, v in ev.brier.items()},
                "brier_referencia": {k: round(v, 4) for k, v in ev.brier_referencia.items()},
                "top5": [
                    {"equipo": f.equipo.nombre, "p_campeon": round(f.p_campeon, 4)}
                    for f in resultado.equipos[:5]
                ],
            }
        )
    _emitir(
        {
            **_metadata(modelo),
            "torneo": torneo_def.nombre,
            "n_simulaciones": n_sim,
            "seed": semilla,
            "real": {
                "campeon": real.campeon.nombre,
                "final": [e.nombre for e in real.finalistas],
            },
            "modelos": por_nivel,
            "avisos": avisos,
        },
        salida,
    )
