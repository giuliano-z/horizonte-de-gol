"""Configuracion de la web desde variables de entorno (ADR-011)."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

PREFIJO = "HDG_"
URL_HISTORIAL = (
    "https://raw.githubusercontent.com/giuliano-z/horizonte-de-gol/registro/historial.json"
)


class ConfiguracionInvalidaError(ValueError):
    """Una variable de entorno tiene un valor que no se puede usar."""


@dataclass(frozen=True)
class ConfiguracionWeb:
    """Rutas a datos y artefactos, y parametros de seguridad (RNF-013)."""

    artefactos_actual: Path
    artefactos_retro: Path
    config: Path
    dataset: Path
    penales: Path
    torneo_retro: Path
    artefactos_clubes: Path
    artefactos_clubes_retro: Path
    config_clubes: Path
    dataset_clubes: Path
    destacados: Path
    congelados: Path
    n_simulaciones: int
    seed: int
    hosts_permitidos: tuple[str, ...]
    proxy_de_confianza: bool
    limite_por_minuto: int
    limite_estaticos_por_minuto: int
    url_repo: str | None
    url_historial: str

    @classmethod
    def desde_entorno(cls, entorno: Mapping[str, str]) -> "ConfiguracionWeb":
        """Lee HDG_*; lo que no esta toma el valor por defecto del repo.

        Raises:
            ConfiguracionInvalidaError: si un numero no es entero positivo o un booleano
                no es "0"/"1".
        """

        def texto(nombre: str, defecto: str) -> str:
            return entorno.get(PREFIJO + nombre, defecto)

        def entero(nombre: str, defecto: int) -> int:
            crudo = texto(nombre, str(defecto))
            try:
                valor = int(crudo)
            except ValueError as e:
                raise ConfiguracionInvalidaError(
                    f"{PREFIJO}{nombre} debe ser un entero, recibido {crudo!r}"
                ) from e
            if valor <= 0:
                raise ConfiguracionInvalidaError(f"{PREFIJO}{nombre} debe ser > 0")
            return valor

        proxy = texto("PROXY_DE_CONFIANZA", "0")
        if proxy not in ("0", "1"):
            raise ConfiguracionInvalidaError(
                f"{PREFIJO}PROXY_DE_CONFIANZA debe ser 0 o 1, recibido {proxy!r}"
            )
        hosts = tuple(h.strip() for h in texto("HOSTS", "*").split(",") if h.strip())
        if not hosts:
            raise ConfiguracionInvalidaError(f"{PREFIJO}HOSTS no puede estar vacio")
        url_repo = texto("URL_REPO", "").strip() or None
        if url_repo is not None and not url_repo.startswith("https://"):
            raise ConfiguracionInvalidaError(f"{PREFIJO}URL_REPO debe empezar con https://")
        url_historial = texto("URL_HISTORIAL", URL_HISTORIAL).strip()
        if not url_historial.startswith("https://"):
            raise ConfiguracionInvalidaError(f"{PREFIJO}URL_HISTORIAL debe empezar con https://")
        return cls(
            artefactos_actual=Path(texto("ARTEFACTOS_ACTUAL", "data/artifacts/actual")),
            artefactos_retro=Path(texto("ARTEFACTOS_RETRO", "data/artifacts/retro")),
            config=Path(texto("CONFIG", "config/default.yaml")),
            dataset=Path(texto("DATASET", "data/raw/international_results.csv")),
            penales=Path(texto("PENALES", "data/raw/shootouts.csv")),
            torneo_retro=Path(texto("TORNEO_RETRO", "data/torneos/mundial_2026.yaml")),
            artefactos_clubes=Path(texto("ARTEFACTOS_CLUBES", "data/artifacts/clubes")),
            artefactos_clubes_retro=Path(
                texto("ARTEFACTOS_CLUBES_RETRO", "data/artifacts/clubes_retro")
            ),
            config_clubes=Path(texto("CONFIG_CLUBES", "config/clubes.yaml")),
            dataset_clubes=Path(texto("DATASET_CLUBES", "data/raw/clubes/argentina.csv")),
            destacados=Path(texto("DESTACADOS", "data/destacados.yaml")),
            congelados=Path(texto("CONGELADOS", "data/destacados_congelados")),
            n_simulaciones=entero("N_SIMULACIONES", 100_000),
            seed=entero("SEED", 2026),
            hosts_permitidos=hosts,
            proxy_de_confianza=proxy == "1",
            limite_por_minuto=entero("LIMITE_POR_MINUTO", 60),
            limite_estaticos_por_minuto=entero("LIMITE_ESTATICOS_POR_MINUTO", 300),
            url_repo=url_repo,
            url_historial=url_historial,
        )
