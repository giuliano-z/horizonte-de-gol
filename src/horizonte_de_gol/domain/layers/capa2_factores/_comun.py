"""Piezas compartidas por los factores de Capa 2 (ADR-008)."""

from horizonte_de_gol.domain.entities import DeltaLogit, Equipo, Partido


def delta_desde_valor(nombre: str, coeficiente: float, valor: float | None) -> DeltaLogit:
    """delta_w = c*x favorece al local; delta_l = -c*x lo desfavorece en la misma medida.

    Un valor None (sin datos para aplicar el factor) da delta 0 y aplicado=False.
    """
    if valor is None:
        return DeltaLogit(nombre_factor=nombre, delta_w=0.0, delta_l=0.0, aplicado=False)
    return DeltaLogit(
        nombre_factor=nombre, delta_w=coeficiente * valor, delta_l=-coeficiente * valor
    )


def resultado_para(equipo: Equipo, partido: Partido) -> int:
    """+1 si `equipo` gano, 0 si empato, -1 si perdio. El partido debe estar jugado."""
    if partido.goles_local is None or partido.goles_visitante is None:
        raise ValueError(f"Partido sin resultado en el historial: {partido}")
    if equipo == partido.equipo_local:
        diferencia = partido.goles_local - partido.goles_visitante
    elif equipo == partido.equipo_visitante:
        diferencia = partido.goles_visitante - partido.goles_local
    else:
        raise ValueError(f"{equipo.nombre} no jugo {partido}")
    return (diferencia > 0) - (diferencia < 0)
