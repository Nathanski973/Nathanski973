"""Page Marchés : climat général, tableau des grands marchés, horaires, comparaison."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from noyau import config, horaires
from noyau import format as fmt
from noyau import indicateurs as ind
from vues import commun

ORDRE_CATEGORIES = ["Actions", "Taux & volatilité", "Devises", "Matières premières", "Crypto"]
PERIODES = {"1 mois": pd.DateOffset(months=1), "3 mois": pd.DateOffset(months=3),
            "6 mois": pd.DateOffset(months=6), "1 an": pd.DateOffset(years=1), "2 ans": pd.DateOffset(years=2)}
BADGES = {"Favorable": ("green", ":material/trending_up:"), "Mitigé": ("orange", ":material/trending_flat:"),
          "Défavorable": ("red", ":material/trending_down:"), "Indéterminé": ("gray", ":material/help:")}


def afficher() -> None:
    p = commun.parametres()
    commun.entete("Marchés", "Vue d'ensemble : actions, taux, devises, matières premières et crypto.")
    commun.bandeau_demo()

    liste = p["listes"]["marches"]
    noms = {ligne["ticker"]: ligne["nom"] for ligne in config.LISTE_MARCHES}
    noms.update({ligne["ticker"]: ligne["nom"] for ligne in liste})
    tickers = [ligne["ticker"] for ligne in liste] + config.INDICES_CLIMAT + ["^VIX"]
    cours, manquants = commun.cours(tickers)
    analyses = {t: ind.analyser(df) for t, df in cours.items() if len(df) >= 30}

    _climat(analyses, noms)
    _horaires(p)

    categories = [c for c in ORDRE_CATEGORIES if any(l["categorie"] == c for l in liste)]
    categories += sorted({l["categorie"] for l in liste} - set(categories))
    for categorie in categories:
        _tableau(categorie, [l for l in liste if l["categorie"] == categorie], cours, analyses)

    _comparaison(liste, cours)
    if manquants:
        st.caption("Symboles sans données : " + ", ".join(manquants)
                   + ". Vérifie leur orthographe dans la page Paramètres.")


def _climat(analyses: dict, noms: dict) -> None:
    vix = analyses.get("^VIX", {}).get("cours")
    climat = ind.climat_marche(analyses, config.INDICES_CLIMAT, noms, vix)
    couleur, icone = BADGES.get(climat["niveau"], BADGES["Indéterminé"])
    with st.container(border=True):
        gauche, droite = st.columns([1, 2.4], gap="large")
        with gauche:
            st.caption("Climat de marché")
            st.badge(climat["niveau"], icon=icone, color=couleur)
            if climat.get("indices_total"):
                st.caption(f"{climat['indices_haussiers']} grand(s) indice(s) sur {climat['indices_total']} "
                           "au-dessus de leur moyenne 200 jours.")
        with droite:
            st.markdown(climat["resume"])
            st.markdown("\n".join(f"- {r}" for r in climat["raisons"]))
            st.caption("Ce climat sert à filtrer les trades de swing. Il ne change rien à ton plan "
                       "d'investissement mensuel, qui continue quoi qu'il arrive.")


def _horaires(p: dict) -> None:
    fuseau = p.get("fuseau_horaire", "America/Cayenne")
    lignes = horaires.etat_places(commun.maintenant_local(), fuseau)
    ouvertes = [l["place"] for l in lignes if l["statut"] == "Ouverte"]
    titre = "Horaires des places, en heure locale"
    titre += f" · ouvertes : {', '.join(ouvertes)}" if ouvertes else " · toutes fermées"
    with st.expander(titre):
        tableau = pd.DataFrame(lignes).rename(columns={"place": "Place", "statut": "État",
                                                       "horaires_locaux": "Séance (heure locale)",
                                                       "prochain": "Prochain changement", "note": "À savoir"})
        st.dataframe(tableau, hide_index=True)
        st.caption("Jours fériés non pris en compte. Trade Republic passe ses ordres sur LS Exchange : "
                   "mieux vaut acheter pendant la séance officielle du titre, quand les écarts sont faibles.")


def _tableau(categorie: str, lignes: list[dict], cours: dict, analyses: dict) -> None:
    rangs = []
    for ligne in lignes:
        a = analyses.get(ligne["ticker"])
        if not a:
            continue
        historique = cours[ligne["ticker"]]["Close"].tail(63).round(6).tolist()
        rangs.append({"Marché": ligne["nom"], "Dernier": a["cours"], "1 jour": a["var_1j"],
                      "1 semaine": a["var_1s"], "1 mois": a["var_1m"], "Depuis le 1er janv.": a["var_ytd"],
                      "1 an": a["var_1a"], "Écart à la MM200": a["ecart_mm200_pct"], "3 derniers mois": historique})
    if not rangs:
        return
    st.subheader(categorie)
    df = pd.DataFrame(rangs)
    pourcentages = ["1 jour", "1 semaine", "1 mois", "Depuis le 1er janv.", "1 an", "Écart à la MM200"]
    st.dataframe(
        commun.tableau_style(df, pourcentages, ["Dernier"]),
        hide_index=True,
        column_config={
            "Marché": st.column_config.TextColumn(width="medium", pinned=True),
            "Écart à la MM200": st.column_config.Column(
                help="Écart entre le cours et sa moyenne des 200 dernières séances. Positif : tendance de fond "
                     "haussière."),
            "3 derniers mois": st.column_config.LineChartColumn(width="medium"),
        },
    )


def _comparaison(liste: list[dict], cours: dict) -> None:
    st.subheader("Comparer les performances")
    disponibles = [l for l in liste if l["ticker"] in cours and l["categorie"] != "Taux & volatilité"]
    if not disponibles:
        return
    noms = [l["nom"] for l in disponibles]
    par_nom = {l["nom"]: l["ticker"] for l in disponibles}
    defaut = [n for n in noms if n in ("S&P 500", "CAC 40", "MSCI World (ETF IWDA, EUR)")] or noms[:3]
    gauche, droite = st.columns([3, 2])
    choix = gauche.multiselect("Séries comparées", noms, default=defaut, max_selections=6)
    periode = droite.segmented_control("Période", list(PERIODES), default="1 an", key="periode_comparaison") or "1 an"
    if not choix:
        st.info("Choisis au moins une série à comparer.")
        return
    fin = max(cours[par_nom[n]].index[-1] for n in choix)
    base = ind.base_100({n: cours[par_nom[n]]["Close"] for n in choix}, fin - PERIODES[periode])
    couleurs = commun.couleurs_stables(choix, st.session_state.setdefault("couleurs_comparaison", {}))
    fig = go.Figure()
    for nom in choix:
        if nom not in base:
            continue
        serie = base[nom].dropna()
        perf = serie.iloc[-1] - 100
        fig.add_trace(go.Scatter(
            x=serie.index, y=serie.values, name=f"{nom} ({fmt.pct(perf)})", mode="lines",
            line=dict(width=2, color=couleurs[nom]),
            hovertemplate=f"{nom} : %{{y:.1f}}<extra></extra>",
        ))
    fig.add_hline(y=100, line=dict(width=1, color=commun.GRIS))
    fig.update_xaxes(tickformat="%d/%m/%y")
    commun.mise_en_page(fig, 420, commun.mention_demo(f"Base 100 il y a {periode}"))
    st.plotly_chart(fig)
    st.caption("Chaque série part de 100 au début de la période : on compare des pourcentages, pas des niveaux. "
               "Indices en devise locale, hors dividendes pour la plupart.")
