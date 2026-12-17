"""Page Guide : la méthode, les règles et les ressources, lues depuis docs/guide.md."""

from __future__ import annotations

import re

import streamlit as st

from noyau.config import RACINE
from vues import commun

FICHIER = RACINE / "docs" / "guide.md"
CLE = "chapitre_guide"


def _nettoyer(corps: str) -> str:
    """Retire les espaces et les séparateurs horizontaux en fin de section."""
    corps = corps.strip()
    while corps.endswith("---"):
        corps = corps[:-3].rstrip()
    return corps


def introduction(texte: str) -> str:
    """Texte placé avant le premier chapitre, sans le titre principal."""
    avant = re.split(r"^## ", texte, maxsplit=1, flags=re.MULTILINE)[0]
    return _nettoyer(re.sub(r"^# .*$", "", avant, count=1, flags=re.MULTILINE))


def sections(texte: str) -> list[tuple[str, str]]:
    """Découpe le guide en sections de niveau 2 (## Titre)."""
    morceaux = re.split(r"^## ", texte, flags=re.MULTILINE)
    resultat = []
    for morceau in morceaux[1:]:
        titre, _, corps = morceau.partition("\n")
        resultat.append((titre.strip(), _nettoyer(corps)))
    return resultat


def _deplacer(titres: list[str], pas: int) -> None:
    rang = titres.index(st.session_state.get(CLE, titres[0])) + pas
    st.session_state[CLE] = titres[max(0, min(len(titres) - 1, rang))]


def afficher() -> None:
    commun.entete("Guide", "La méthode : priorités, enveloppes, swing trading, routine, fiscalité, ressources.")
    if not FICHIER.exists():
        st.error(f"Guide introuvable : {FICHIER}")
        return
    texte = FICHIER.read_text(encoding="utf-8")
    parties = sections(texte)
    if not parties:
        st.markdown(texte)
        return
    titres = [t for t, _ in parties]
    if st.session_state.get(CLE) not in titres:
        st.session_state[CLE] = titres[0]
    choix = st.selectbox("Chapitre", titres, key=CLE)
    rang = titres.index(choix)
    if rang == 0:
        intro = introduction(texte)
        if intro:
            st.markdown(intro)
    st.markdown(f"## {choix}\n\n" + dict(parties)[choix])

    st.divider()
    gauche, milieu, droite = st.columns([1, 2, 1], vertical_alignment="center")
    gauche.button(
        "Précédent",
        icon=":material/arrow_back:",
        on_click=_deplacer,
        args=(titres, -1),
        disabled=rang == 0,
        width="stretch",
    )
    milieu.caption(f"Chapitre {rang + 1} sur {len(titres)}. Le guide complet est aussi dans docs/guide.md.")
    droite.button(
        "Suivant",
        icon=":material/arrow_forward:",
        on_click=_deplacer,
        args=(titres, 1),
        disabled=rang == len(titres) - 1,
        width="stretch",
    )
