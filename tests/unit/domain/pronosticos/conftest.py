"""Torneo chico de ejemplo: una fecha de zonas y una final neutral."""

from dataclasses import replace
from datetime import date

import pytest

from horizonte_de_gol.domain.entities import PrediccionWDL, TipoSede
from horizonte_de_gol.domain.pronosticos.calendario import Cruce, Fase, Tanda, Torneo

FECHA_1 = Tanda(
    id="fecha-01",
    nombre="Fecha 1",
    fecha=date(2027, 1, 24),
    fase=Fase.ZONAS,
    sede=TipoSede.LOCAL,
    cruces=(Cruce("River", "Boca"), Cruce("Racing", "Huracan")),
)
FINAL = Tanda(
    id="final",
    nombre="Final",
    fecha=date(2027, 6, 6),
    fase=Fase.ELIMINACION,
    sede=TipoSede.NEUTRAL,
    cruces=(Cruce("River", "Boca"),),
)


@pytest.fixture
def torneo() -> Torneo:
    return Torneo(
        id="apertura-2027",
        nombre="Apertura 2027",
        torneo_fuente="Primera Division - Apertura",
        desde=date(2027, 1, 20),
        hasta=date(2027, 12, 31),
        config_sha256="0" * 64,
        referencia_historica=PrediccionWDL(0.43, 0.31, 0.26),
        tandas=(
            FECHA_1,
            replace(
                FECHA_1,
                id="fecha-02",
                fecha=date(2027, 1, 31),
                cruces=(Cruce("Huracan", "River"), Cruce("Boca", "Racing")),
            ),
            FINAL,
        ),
        resultados=(),
        excluidos=(),
    )
