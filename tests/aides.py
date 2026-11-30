"""Outils communs aux tests hors ligne : fixtures et faux client réseau."""

from __future__ import annotations

from pathlib import Path

from assistant.collecte.outils import AccesRefuse

FIXTURES = Path(__file__).with_name("fixtures")


def fixture(nom: str) -> str:
    return (FIXTURES / nom).read_text(encoding="utf-8")


class FauxClient:
    """Remplace ``outils.Client`` : répond à partir d'un dictionnaire url → texte, sans réseau.

    ``refus`` : URL pour lesquelles le « serveur » refuse (comme un 403 de Cloudflare).
    ``erreurs`` : URL qui lèvent une exception quelconque (réseau coupé).
    """

    def __init__(self, pages: dict[str, str], refus=frozenset(), erreurs=frozenset(), defaut="<html></html>"):
        self.pages, self.refus, self.erreurs, self.defaut = pages, set(refus), set(erreurs), defaut
        self.demandes: list[str] = []

    def telecharger(self, url: str, utiliser_cache: bool = True) -> str:
        self.demandes.append(url)
        if url in self.refus:
            raise AccesRefuse(url, "HTTP 403 : le serveur refuse les robots — Cloudflare (protection anti-robot).")
        if url in self.erreurs:
            raise ConnectionError("réseau indisponible")
        return self.pages.get(url, self.defaut)
