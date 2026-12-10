"""Errores de la capa de aplicacion."""


class ErrorDeAplicacion(Exception):
    """Algo que el usuario puede corregir (archivo faltante, torneo invalido, paso previo).

    El mensaje dice que falta o que correr; la CLI lo imprime y la web no arranca.
    """
