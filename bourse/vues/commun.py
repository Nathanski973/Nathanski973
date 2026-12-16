"""Éléments partagés par toutes les pages : paramètres, cours, couleurs, mise en forme."""

from __future__ import annotations

import math
import os
from collections.abc import Iterable
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from noyau import config, donnees
from noyau import format as fmt

# Palette catégorielle validée (ordre fixe, jamais recyclé) et couleurs d'état.
PALETTE_CLAIR = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
PALETTE_SOMBRE = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
BLEUS = {"clair": "#cce3fd", "moyen": "#84b9f3", "fonce": "#1b64be"}
GRIS = "#8c8c8c"


def sombre() -> bool:
    try:
        return st.context.theme.type == "dark"
    except Exception:  # contexte de test sans navigateur
        return False


def palette() -> list[str]:
    return PALETTE_SOMBRE if sombre() else PALETTE_CLAIR


def couleur_hausse() -> str:
    return "#53c556" if sombre() else "#006c10"


def couleur_baisse() -> str:
    return "#eb6263" if sombre() else "#b3261e"


BOUGIE_HAUSSE = "#0aac23"
BOUGIE_BAISSE = "#dc3c3d"


# --------------------------------------------------------------------------
# Paramètres et messages
# --------------------------------------------------------------------------


def parametres() -> dict:
    if "bourse_parametres" not in st.session_state:
        st.session_state.bourse_parametres = config.charger_parametres()
    p = st.session_state.bourse_parametres
    if p.get("_avertissement"):
        st.warning(p["_avertissement"], icon=":material/warning:")
    return p


def enregistrer_parametres(p: dict) -> None:
    config.sauvegarder_parametres(p)
    st.session_state.bourse_parametres = config.charger_parametres()


def flash(message: str) -> None:
    """Message affiché après le prochain rechargement de la page."""
    st.session_state["_flash"] = message


def afficher_flash() -> None:
    message = st.session_state.pop("_flash", None)
    if message:
        st.success(message, icon=":material/check_circle:")


def entete(titre: str, sous_titre: str) -> None:
    st.title(titre)
    st.caption(sous_titre)
    afficher_flash()


def maintenant_local() -> datetime:
    fuseau = parametres().get("fuseau_horaire", "America/Cayenne")
    try:
        return datetime.now(ZoneInfo(fuseau))
    except Exception:
        return datetime.now(ZoneInfo("America/Cayenne"))


# --------------------------------------------------------------------------
# Cours
# --------------------------------------------------------------------------


def mode_demo() -> bool:
    if "demo" not in st.session_state:
        st.session_state.demo = os.environ.get("BOURSE_DEMO", "") == "1"
    return bool(st.session_state.demo)


@st.cache_data(ttl=900, show_spinner=False)
def _cours_caches(tickers: tuple[str, ...], demo: bool, periode: str):
    return donnees.recuperer(tickers, demo=demo, periode=periode)


def vider_cache_cours() -> None:
    _cours_caches.clear()


def cours(tickers: Iterable[str], periode: str = "2y") -> tuple[dict[str, pd.DataFrame], list[str]]:
    """Cours quotidiens des symboles demandés ; arrête la page proprement en cas d'échec."""
    symboles = tuple(donnees.symboles(tickers))
    if not symboles:
        return {}, []
    with st.spinner("Récupération des cours…"):
        try:
            return _cours_caches(symboles, mode_demo(), periode)
        except donnees.ErreurDonnees as exc:
            st.error(f"{exc}\n\nPour explorer l'outil malgré tout, active le **mode démo** dans la barre "
                     "latérale (données simulées).", icon=":material/cloud_off:")
            st.stop()


def bandeau_demo() -> None:
    if mode_demo():
        st.warning("**Mode démo** : toutes les valeurs de marché de cette page sont **simulées**. "
                   "Elles ne reflètent pas le marché réel.", icon=":material/science:")


def mention_demo(titre: str) -> str:
    return f"{titre} — DONNÉES SIMULÉES" if mode_demo() else titre


def barre_laterale() -> None:
    with st.sidebar:
        mode_demo()
        st.toggle("Mode démo (données simulées)", key="demo",
                  help="Génère des cours fictifs pour découvrir l'outil sans connexion. "
                       "À désactiver pour voir le vrai marché.")
        if st.button("Actualiser les cours", icon=":material/refresh:", width="stretch"):
            vider_cache_cours()
            st.rerun()
        heure = maintenant_local()
        st.caption(f"Heure locale : {heure:%d/%m/%Y %H:%M} ({heure.tzinfo})")
        st.caption("Cours Yahoo Finance, différés d'environ 15 min et gardés en mémoire 15 min.")
        st.divider()
        st.caption("Outil d'aide à la réflexion, pas un conseil en investissement. "
                   "Investir comporte un risque de perte en capital.")


# --------------------------------------------------------------------------
# Mise en forme
# --------------------------------------------------------------------------


def prix(x: float) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    if abs(x) < 2:
        return fmt.nombre(x, 4)
    if abs(x) >= 10_000:
        return fmt.nombre(x, 0)
    return fmt.nombre(x, 2)


def style_variation(valeur: float, decimales: int = 1) -> str:
    """Vert si hausse, rouge si baisse ; rien si la valeur affichée vaut zéro."""
    if valeur is None or (isinstance(valeur, float) and math.isnan(valeur)) or round(valeur, decimales) == 0:
        return ""
    return f"color: {couleur_hausse() if valeur > 0 else couleur_baisse()}"


def tableau_style(df: pd.DataFrame, pct: list[str], prix_cols: list[str] = (), autres: dict | None = None):
    """Styler : pourcentages signés et colorés, prix au format français."""
    formats = {c: (lambda v: fmt.pct(v)) for c in pct}
    formats.update({c: prix for c in prix_cols})
    formats.update(autres or {})
    return df.style.format(formats, na_rep="—").map(style_variation, subset=list(pct))


def mise_en_page(fig: go.Figure, hauteur: int = 380, titre: str | None = None) -> go.Figure:
    fig.update_layout(
        height=hauteur,
        title=dict(text=titre, font=dict(size=15)) if titre else None,
        margin=dict(l=8, r=8, t=48 if titre else 16, b=8),
        separators=", ",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0, title=None),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridwidth=1)
    return fig


def couleurs_stables(noms: list[str], memoire: dict[str, int]) -> dict[str, str]:
    """La couleur suit la série, pas son rang à l'écran.

    Une série garde sa couleur tant qu'elle reste affichée ; une nouvelle série prend la
    première couleur libre, dans l'ordre fixe de la palette. `memoire` (gardée dans
    st.session_state par l'appelant) retient les attributions d'un affichage à l'autre.
    La palette n'est jamais recyclée : l'appelant limite le nombre de séries.
    """
    pal = palette()
    if len(noms) > len(pal):
        raise ValueError(f"Au plus {len(pal)} séries par graphique.")
    for nom in [n for n in memoire if n not in noms]:
        del memoire[nom]
    prises = set(memoire.values())
    for nom in noms:
        if nom not in memoire:
            memoire[nom] = next(i for i in range(len(pal)) if i not in prises)
            prises.add(memoire[nom])
    return {nom: pal[memoire[nom]] for nom in noms}
