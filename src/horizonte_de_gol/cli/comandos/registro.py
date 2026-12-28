"""Comando `registro` - pronosticos automaticos de clubes (RF-023, RF-024, ADR-015)."""

from datetime import UTC, datetime
from pathlib import Path

import typer

from horizonte_de_gol.aplicacion import registro
from horizonte_de_gol.aplicacion.errores import ErrorDeAplicacion
from horizonte_de_gol.cli._comun import imprimir_avisos, salir_con_error
from horizonte_de_gol.domain.pronosticos.calendario import Torneo
from horizonte_de_gol.domain.pronosticos.puntaje import HORA_ARGENTINA
from horizonte_de_gol.infrastructure.data_loaders.calendario import (
    CalendarioInvalidoError,
    cargar_calendarios,
)
from horizonte_de_gol.infrastructure.data_loaders.futbol_argentino import CLUBES
from horizonte_de_gol.infrastructure.persistence.registro_store import (
    RegistroInvalidoError,
    leer_tandas,
    verificar_historial_git,
)

app = typer.Typer(help="Publica, puntua y verifica el registro de pronosticos (RF-023/024).")

RAIZ = typer.Argument(..., help="Copia local de la rama `registro`.")
CALENDARIOS = typer.Option(Path("data/pronosticos"), help="Carpeta con los calendarios YAML.")
AHORA = typer.Option(None, help="Fecha y hora ISO con zona, para ensayos (por defecto, ahora).")


def _ahora(valor: str | None) -> datetime:
    if valor is None:
        return datetime.now(UTC).replace(microsecond=0)
    try:
        momento = datetime.fromisoformat(valor)
    except ValueError:
        momento = None
    if momento is None or momento.tzinfo is None:
        salir_con_error(f"--ahora debe ser ISO con zona, recibido '{valor}'")
    return momento.astimezone(UTC)


def _calendarios(carpeta: Path) -> tuple[Torneo, ...]:
    try:
        return cargar_calendarios(carpeta, CLUBES)
    except CalendarioInvalidoError as e:
        salir_con_error(str(e))


@app.command()
def ingerir(
    raiz: Path = RAIZ,
    origen: Path = typer.Option(..., help="Carpeta `data/` de futbol-argentino-data."),
    total_aceptado: int | None = typer.Option(
        None, help="Acepta una baja de partidos si el total queda exactamente en este numero."
    ),
) -> None:
    """Actualiza el dataset del registro. Si la fuente falla, conserva el anterior."""
    try:
        antes, ahora = registro.ingerir(raiz, origen, total_aceptado)
    except ErrorDeAplicacion as e:
        salir_con_error(str(e))
    typer.echo(f"{ahora} partidos ({ahora - antes} nuevos)")


@app.command()
def publicar(
    raiz: Path = RAIZ,
    codigo: str = typer.Option(..., help="Commit de main con el que se calcula."),
    corrida: str = typer.Option(..., help="Enlace a la corrida que lo publica."),
    config: Path = typer.Option(Path("config/clubes.yaml"), help="Config del modelo de clubes."),
    calendarios: Path = CALENDARIOS,
    ahora: str | None = AHORA,
) -> None:
    """Escribe los pronosticos de la tanda que toca. Nunca modifica una ya publicada."""
    try:
        ruta = registro.publicar(
            raiz, _calendarios(calendarios), config, _ahora(ahora), codigo, corrida
        )
    except (ErrorDeAplicacion, RegistroInvalidoError, ValueError, RuntimeError) as e:
        salir_con_error(str(e))
    typer.echo(f"Tanda nueva: {ruta}" if ruta else "No hay ninguna tanda para publicar")


@app.command()
def puntuar(raiz: Path = RAIZ, calendarios: Path = CALENDARIOS, ahora: str | None = AHORA) -> None:
    """Recalcula `historial.json` completo desde los pronosticos y los resultados.

    Si algun resultado no se puede leer, escribe el historial igual y termina con codigo 1.
    """
    hoy = _ahora(ahora).astimezone(HORA_ARGENTINA).date()
    try:
        r = registro.puntuar(raiz, _calendarios(calendarios), hoy)
    except (ErrorDeAplicacion, RegistroInvalidoError, ValueError) as e:
        salir_con_error(str(e))
    registro.guardar_historial(raiz, r.historial)
    imprimir_avisos(list(r.avisos))
    s = r.historial.resumen
    if s is None:
        typer.echo("Todavia no hay partidos puntuados")
    else:
        typer.echo(
            f"{s.n_partidos} partidos. Aciertos: modelo {s.modelo.aciertos}, historica "
            f"{s.historica.aciertos}, local {s.aciertos_local}. Log-loss: modelo "
            f"{s.modelo.log_loss:.4f}, historica {s.historica.log_loss:.4f}"
        )
    if r.problemas:
        salir_con_error("; ".join(r.problemas))


@app.command()
def verificar(
    raiz: Path = RAIZ,
    sin_git: bool = typer.Option(False, help="Solo esquema y cadena de huellas."),
) -> None:
    """Comprueba que ningun archivo de `pronosticos/` haya cambiado (R18).

    `historial.json` no se verifica: se recalcula entero con `registro puntuar`.

    Ejemplo:

        git clone -b registro https://github.com/giuliano-z/horizonte-de-gol registro
        horizonte-de-gol registro verificar registro
    """
    try:
        archivos = leer_tandas(raiz)
        if not sin_git:
            verificar_historial_git(raiz, archivos)
    except RegistroInvalidoError as e:
        salir_con_error(str(e))
    typer.echo(f"{len(archivos)} tandas verificadas")
