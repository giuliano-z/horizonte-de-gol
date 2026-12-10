"""Conversion de resultados del dominio a dicts JSON para la CLI (y despues, la web)."""

from horizonte_de_gol.domain.entities import (
    COLUMNAS_RESUMEN,
    ContextoPrediccion,
    ParametrosCapa1,
    ResultadoTorneo,
)
from horizonte_de_gol.domain.interfaces import CapaPredictiva
from horizonte_de_gol.domain.layers.capa1_dixon_coles.predictor import (
    Capa1Predictor,
    goles_esperados,
)
from horizonte_de_gol.domain.layers.capa2_factores.integrador import IntegradorCapa2
from horizonte_de_gol.domain.layers.capa3_montecarlo.resumen import ordenar_resumen


def prediccion_como_dict(
    predictor: CapaPredictiva, contexto: ContextoPrediccion, dixon_coles: ParametrosCapa1 | None
) -> dict[str, object]:
    """P(G/E/P) final; con Dixon-Coles, goles esperados y marcador mas probable; con
    Capa 2, la base y el desglose por factor (RF-009)."""
    prediccion = predictor.predecir(contexto)
    salida: dict[str, object] = {
        "p_local": round(prediccion.p_w, 3),
        "p_empate": round(prediccion.p_d, 3),
        "p_visitante": round(prediccion.p_l, 3),
    }
    if dixon_coles is not None:
        lam, mu = goles_esperados(dixon_coles, contexto)
        matriz = Capa1Predictor(dixon_coles).matriz_goles(contexto)
        salida["goles_esperados"] = [round(lam, 2), round(mu, 2)]
        salida["marcador_mas_probable"] = list(matriz.marcador_mas_probable)
        salida["baja_confianza"] = matriz.baja_confianza
    if isinstance(predictor, IntegradorCapa2):
        base = predictor.p_base.predecir(contexto)
        salida["base"] = {
            "p_local": round(base.p_w, 3),
            "p_empate": round(base.p_d, 3),
            "p_visitante": round(base.p_l, 3),
        }
        salida["desglose"] = {
            nombre: {
                "aplicado": c.delta.aplicado,
                "delta_w": round(c.delta.delta_w, 4),
                "delta_l": round(c.delta.delta_l, 4),
                "cambio_p_local": round(c.cambio_p_w, 4),
                "cambio_p_empate": round(c.cambio_p_d, 4),
                "cambio_p_visitante": round(c.cambio_p_l, 4),
            }
            for nombre, c in prediccion.desglose.items()
        }
    return salida


def resumen_como_dict(resultado: ResultadoTorneo, ordenar_por: str) -> dict[str, object]:
    """Resumen por equipo (RF-012) y finales mas frecuentes."""
    return {
        "torneo": resultado.torneo,
        "n_simulaciones": resultado.n_simulaciones,
        "seed": resultado.seed,
        "ordenado_por": ordenar_por,
        "equipos": [
            {
                "equipo": f.equipo.nombre,
                "grupo": f.grupo,
                "p_posicion": [round(p, 4) for p in f.p_posicion],
                **{col: round(float(getattr(f, col)), 4) for col in COLUMNAS_RESUMEN},
            }
            for f in ordenar_resumen(resultado.equipos, ordenar_por)
        ],
        "finales_frecuentes": [
            {
                "equipo_a": fp.equipo_a.nombre,
                "equipo_b": fp.equipo_b.nombre,
                "probabilidad": round(fp.probabilidad, 4),
            }
            for fp in resultado.finales_frecuentes
        ],
    }
