"""Un partido de eliminacion directa: 90 minutos, alargue y penales (ADR-009, RF-020).

Lo usan el Monte Carlo (quien pasa en cada cruce de la llave) y la web (la
probabilidad de cada desenlace de una final).
"""

from dataclasses import dataclass

from horizonte_de_gol.domain.entities import PrediccionWDL

FRACCION_ALARGUE = 1.0 / 3.0
"""El alargue dura 30 de 90 minutos: las tasas de gol se escalan por 1/3."""

P_PENALES = 0.5
"""Los penales se tratan como una moneda (ADR-009)."""

_TOLERANCIA = 1e-3


@dataclass(frozen=True)
class ProbabilidadesEliminacion:
    """Como se define un partido que no puede terminar empatado, desde el local.

    Los cinco desenlaces suman 1: gana el local o el visitante en los 90 minutos,
    gana uno u otro en el alargue, o se define por penales.
    """

    local_90: float
    visitante_90: float
    local_alargue: float
    visitante_alargue: float
    penales: float
    p_penales_local: float

    def __post_init__(self) -> None:
        valores = (
            self.local_90,
            self.visitante_90,
            self.local_alargue,
            self.visitante_alargue,
            self.penales,
            self.p_penales_local,
        )
        if any(not 0.0 <= v <= 1.0 for v in valores):
            raise ValueError(f"probabilidades fuera de [0, 1]: {valores!r}")
        total = sum(valores[:5])
        if abs(total - 1.0) >= _TOLERANCIA:
            raise ValueError(f"los desenlaces deben sumar 1.0 (+-0.001), sumaron {total!r}")

    @property
    def pasa_local(self) -> float:
        """P(el local gana el partido), sumando los 90 minutos, el alargue y los penales."""
        return self.local_90 + self.local_alargue + self.penales * self.p_penales_local

    @property
    def pasa_visitante(self) -> float:
        return 1.0 - self.pasa_local

    @property
    def alargue(self) -> float:
        """P(los 90 minutos terminan empatados y se juega el alargue)."""
        return self.local_alargue + self.visitante_alargue + self.penales


def probabilidades_eliminacion(
    noventa: PrediccionWDL,
    alargue: tuple[float, float, float],
    p_penales_local: float = P_PENALES,
) -> ProbabilidadesEliminacion:
    """Combina los 90 minutos con el alargue y los penales.

    Args:
        noventa: P(G)/P(E)/P(P) del local en los 90 minutos.
        alargue: P(G)/P(E)/P(P) del local en los 30 minutos de alargue.
        p_penales_local: P(el local gana la tanda de penales).

    Raises:
        ValueError: si `alargue` no es una distribucion o `p_penales_local` no esta en [0, 1].
    """
    a_w, a_d, a_l = alargue
    if any(not 0.0 <= v <= 1.0 for v in alargue) or abs(a_w + a_d + a_l - 1.0) >= _TOLERANCIA:
        raise ValueError(f"el alargue debe ser una distribucion G/E/P, recibido {alargue!r}")
    if not 0.0 <= p_penales_local <= 1.0:
        raise ValueError(f"p_penales_local fuera de [0, 1]: {p_penales_local!r}")
    return ProbabilidadesEliminacion(
        local_90=noventa.p_w,
        visitante_90=noventa.p_l,
        local_alargue=noventa.p_d * a_w,
        visitante_alargue=noventa.p_d * a_l,
        penales=noventa.p_d * a_d,
        p_penales_local=p_penales_local,
    )
