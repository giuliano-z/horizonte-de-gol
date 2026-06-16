"""
Tests para ClassificationEngine (ADR-004, RNF-004).
"""


def test_sin_mejores_terceros() -> None:
    """
    Dado un torneo donde mejores_terceros=0,
    cuando se llama a seleccionar(),
    entonces ResultadoClasificacion.mejores_terceros es lista vacía.
    """
    pass


def test_seleccion_basica() -> None:
    """
    Dado 12 grupos con resultados distintos (sin empates en ningún criterio),
    cuando se seleccionan los 8 mejores terceros,
    entonces los 8 seleccionados son los que tienen mayor puntuación
    (criterio primario) y la lista tiene exactamente 8 elementos.
    """
    pass


def test_desempate_por_diferencia_de_goles() -> None:
    """
    Dados dos terceros con mismos puntos pero distinta diferencia de goles,
    cuando se aplica el desempate,
    entonces el de mayor diferencia de goles clasifica.
    """
    pass


def test_desempate_por_tarjetas() -> None:
    """
    Dados dos terceros con mismos puntos, diferencia de goles y goles a favor,
    cuando se aplica el criterio de tarjetas,
    entonces el de menor suma de tarjetas clasifica.
    """
    pass


def test_desempate_por_sorteo_es_determinista() -> None:
    """
    Dado empate perfecto en todos los criterios entre dos terceros borderline,
    cuando se ejecuta la selección dos veces con el mismo seed,
    entonces el mismo equipo clasifica en ambas ejecuciones.
    """
    pass


def test_cantidad_exacta_de_clasificados() -> None:
    """
    Dado un torneo de 12 grupos con mejores_terceros=8,
    cuando se ejecuta la selección,
    entonces ResultadoClasificacion.mejores_terceros tiene exactamente 8
    elementos.
    """
    pass


def test_criterio_invalido_lanza_excepcion() -> None:
    """
    Dado un CriterioClasificacion con un criterio de desempate no reconocido,
    cuando se construye el objeto,
    entonces lanza ValueError antes de llegar a la simulación.
    """
    pass
