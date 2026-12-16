"""Mise en forme des nombres à la française : 1 234,56 € et +3,2 %."""

from __future__ import annotations

import math

ESPACE = " "  # espace insécable : « 1 234 » ne se coupe pas en fin de ligne


def _vide(x: float | None) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def nombre(x: float | None, decimales: int = 2, signe: bool = False) -> str:
    if _vide(x):
        return "—"
    if round(x, decimales) == 0:
        x, signe = 0.0, False  # ni « +0,0 » ni « -0,0 » : zéro n'a pas de signe
    texte = f"{x:{'+' if signe else ''},.{decimales}f}"
    return texte.replace(",", " ").replace(".", ",").replace(" ", ESPACE)


def euros(x: float | None, decimales: int = 2, signe: bool = False) -> str:
    return "—" if _vide(x) else f"{nombre(x, decimales, signe)}{ESPACE}€"


def pct(x: float | None, decimales: int = 1, signe: bool = True) -> str:
    return "—" if _vide(x) else f"{nombre(x, decimales, signe)}{ESPACE}%"
