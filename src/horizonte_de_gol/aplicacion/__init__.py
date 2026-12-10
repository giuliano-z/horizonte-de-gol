"""Capa de aplicacion (ADR-011): casos de uso compartidos por la CLI y la web.

Carga artefactos con `infrastructure/`, arma el dominio y devuelve datos. No
imprime ni conoce Typer ni FastAPI: cada composition root decide como mostrar
errores y avisos.
"""
