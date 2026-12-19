"""Génération des pages de guide statiques (une page par build, ouvrable sans serveur)."""
from .generate import archive, generate

__all__ = ["archive", "generate"]
