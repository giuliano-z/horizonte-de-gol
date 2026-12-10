"""Errores de infraestructura que el composition root traduce a mensajes de CLI/web."""


class ArtefactoNoDisponibleError(RuntimeError):
    """Falta un artefacto entrenado (o un parametro sin calibrar).

    El mensaje siempre dice que comando hay que correr para generarlo
    (spec RF-002 N1, RF-013: "informa que paso previo falta ejecutar").
    """
