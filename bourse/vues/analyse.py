"""Page Analyse swing : la liste de suivi passée au crible, puis un graphique détaillé."""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from noyau import format as fmt
from noyau import indicateurs as ind
from noyau import risque
from vues import commun

FILTRES = {"Toutes": None, "Tendance haussière": "tendance_haussiere", "Repli en tendance": "repli",
           "Cassure 20 jours": "cassure_20j", "Prudence": "prudence"}
PERIODES = {"3 mois": pd.DateOffset(months=3), "6 mois": pd.DateOffset(months=6),
            "1 an": pd.DateOffset(years=1), "2 ans": pd.DateOffset(years=2)}
ICONES = {"positif": ":material/check_circle:", "neutre": ":material/info:", "prudence": ":material/warning:"}


def afficher() -> None:
    p = commun.parametres()
    commun.entete("Analyse swing", "Ta liste de suivi passée au crible : tendance, élan, volatilité et "
                                   "configurations à surveiller.")
    commun.bandeau_demo()
    liste = p["listes"]["swing"]
    if not liste:
        st.info("Ta liste de suivi est vide : ajoute des symboles dans la page Paramètres.")
        return
    cours, manquants = commun.cours([l["ticker"] for l in liste])
    analyses = {t: ind.analyser(df) for t, df in cours.items() if len(df) >= 30}
    noms = {l["ticker"]: l["nom"] for l in liste}

    filtre = st.pills("Filtrer", list(FILTRES), default="Toutes", key="filtre_swing") or "Toutes"
    lignes = []
    for ligne in liste:
        a = analyses.get(ligne["ticker"])
        if not a:
            continue
        codes = {s.code for s in a["signaux"]}
        tons = {s.ton for s in a["signaux"]}
        cible = FILTRES[filtre]
        if cible == "prudence" and "prudence" not in tons:
            continue
        if cible and cible != "prudence" and cible not in codes:
            continue
        lignes.append({
            "Titre": ligne["nom"], "Symbole": ligne["ticker"], "Cours": a["cours"], "1 jour": a["var_1j"],
            "1 mois": a["var_1m"], "Tendance": a["tendance"], "RSI 14": a["rsi"], "ATR %": a["atr_pct"],
            "Sous le plus haut 1 an": a["ecart_plus_haut_pct"],
            "Configurations": " · ".join(s.libelle for s in a["signaux"] if s.code != "tendance_haussiere"
                                         and s.code != "tendance_baissiere") or "—",
        })
    if lignes:
        df = pd.DataFrame(lignes)
        st.dataframe(
            commun.tableau_style(df, ["1 jour", "1 mois", "Sous le plus haut 1 an"], ["Cours"],
                                 {"RSI 14": lambda v: fmt.nombre(v, 0), "ATR %": lambda v: fmt.pct(v, 1, False)}),
            hide_index=True,
            height="content",
            column_config={
                "Titre": st.column_config.TextColumn(pinned=True),
                "RSI 14": st.column_config.Column(help="Élan sur 14 séances : > 70 surachat, < 30 survente."),
                "ATR %": st.column_config.Column(help="Amplitude moyenne d'une séance, en % du cours."),
                "Configurations": st.column_config.TextColumn(width="large"),
            },
        )
    else:
        st.info("Aucun titre ne correspond à ce filtre aujourd'hui. C'est une information en soi : "
                "pas de configuration, pas de trade.")
    if manquants:
        st.caption("Symboles sans données : " + ", ".join(manquants) + ".")

    disponibles = [l["ticker"] for l in liste if l["ticker"] in analyses]
    if not disponibles:
        return
    st.divider()
    gauche, milieu, droite = st.columns([2.2, 1.6, 1])
    choix = gauche.selectbox("Graphique détaillé", disponibles, format_func=lambda t: f"{noms.get(t, t)} ({t})")
    periode = milieu.segmented_control("Période", list(PERIODES), default="6 mois", key="periode_detail") or "6 mois"
    avec_bollinger = droite.toggle("Bollinger", help="Bandes à 2 écarts-types autour de la moyenne 20 jours.")
    df = cours[choix]
    st.plotly_chart(graphique(df, noms.get(choix, choix), PERIODES[periode], avec_bollinger,
                              crypto=choix.endswith(("-EUR", "-USD"))))
    lecture, preparation = st.columns(2, gap="large")
    with lecture:
        _lecture(analyses[choix])
    with preparation:
        _preparation(p, analyses[choix])


def graphique(df: pd.DataFrame, nom: str, duree: pd.DateOffset, avec_bollinger: bool, crypto: bool = False) -> go.Figure:
    pal = commun.palette()
    cloture = df["Close"]
    series = {"MM20": ind.sma(cloture, 20), "MM50": ind.sma(cloture, 50), "MM200": ind.sma(cloture, 200)}
    basse, _, haute = ind.bollinger(cloture)
    valeur_rsi = ind.rsi(cloture)
    debut = df.index[-1] - duree
    vue = df[df.index >= debut]
    volume_utile = vue["Volume"].fillna(0).gt(0).any()

    lignes = 3 if volume_utile else 2
    hauteurs = [0.62, 0.14, 0.24] if volume_utile else [0.72, 0.28]
    fig = make_subplots(rows=lignes, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=hauteurs)
    fig.add_trace(go.Candlestick(
        x=vue.index, open=vue["Open"], high=vue["High"], low=vue["Low"], close=vue["Close"], name="Cours",
        increasing=dict(line=dict(color=commun.BOUGIE_HAUSSE, width=1), fillcolor=commun.BOUGIE_HAUSSE),
        decreasing=dict(line=dict(color=commun.BOUGIE_BAISSE, width=1), fillcolor=commun.BOUGIE_BAISSE),
        showlegend=False,
    ), row=1, col=1)
    if avec_bollinger:
        fig.add_trace(go.Scatter(x=vue.index, y=haute.loc[vue.index], mode="lines", name="Bollinger",
                                 line=dict(width=1, color=commun.GRIS), legendgroup="b"), row=1, col=1)
        fig.add_trace(go.Scatter(x=vue.index, y=basse.loc[vue.index], mode="lines", name="Bollinger",
                                 line=dict(width=1, color=commun.GRIS), fill="tonexty",
                                 fillcolor="rgba(140,140,140,0.10)", legendgroup="b", showlegend=False),
                      row=1, col=1)
    for (nom_mm, serie), couleur in zip(series.items(), pal[:3]):
        fig.add_trace(go.Scatter(x=vue.index, y=serie.loc[vue.index], mode="lines", name=nom_mm,
                                 line=dict(width=2, color=couleur)), row=1, col=1)
    if volume_utile:
        fig.add_trace(go.Bar(x=vue.index, y=vue["Volume"], name="Volume", marker_color=commun.GRIS,
                             showlegend=False, hovertemplate="Volume : %{y:,.0f}<extra></extra>"), row=2, col=1)
    ligne_rsi = lignes
    fig.add_trace(go.Scatter(x=vue.index, y=valeur_rsi.loc[vue.index], mode="lines", name="RSI 14",
                             line=dict(width=2, color=pal[0]), showlegend=False,
                             hovertemplate="RSI : %{y:.0f}<extra></extra>"), row=ligne_rsi, col=1)
    for seuil in (30, 70):
        fig.add_hline(y=seuil, line=dict(width=1, color=commun.GRIS), row=ligne_rsi, col=1)
    fig.update_yaxes(range=[0, 100], tickvals=[30, 50, 70], title_text="RSI", row=ligne_rsi, col=1)
    if volume_utile:
        fig.update_yaxes(title_text="Volume", showticklabels=False, row=2, col=1)
    fig.update_xaxes(rangeslider_visible=False, tickformat="%d/%m/%y")
    if not crypto:
        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    commun.mise_en_page(fig, 620, commun.mention_demo(nom))
    return fig


def _zone_rsi(valeur: float) -> str:
    if math.isnan(valeur):
        return "pas assez d'historique"
    if valeur >= 70:
        return "zone de surachat"
    if valeur <= 30:
        return "zone de survente"
    return "zone neutre, entre 30 et 70"


def _lecture(a: dict) -> None:
    st.subheader("Ce que dit le graphique")
    st.markdown(
        f"- **Tendance de fond : {a['tendance'].lower()}.** Cours {commun.prix(a['cours'])}, "
        f"moyenne 50 jours {commun.prix(a['mm50'])}, moyenne 200 jours {commun.prix(a['mm200'])}.\n"
        f"- **Élan (RSI 14) : {fmt.nombre(a['rsi'], 0)}**, {_zone_rsi(a['rsi'])}.\n"
        f"- **Volatilité :** une séance fait en moyenne {fmt.pct(a['atr_pct'], 1, False)} d'amplitude "
        f"(ATR = {commun.prix(a['atr'])}).\n"
        f"- **Plus haut sur un an :** {commun.prix(a['plus_haut_1a'])}, soit {fmt.pct(a['ecart_plus_haut_pct'])} "
        "par rapport au cours actuel."
    )
    signaux = [s for s in a["signaux"] if s.code not in ("tendance_haussiere", "tendance_baissiere")]
    if not signaux:
        st.info("Aucune configuration particulière aujourd'hui. Pas de configuration, pas de trade.",
                icon=":material/hourglass_empty:")
    for s in signaux:
        texte = f"**{s.libelle}.** {s.explication}"
        if s.ton == "positif":
            st.success(texte, icon=ICONES[s.ton])
        elif s.ton == "prudence":
            st.warning(texte, icon=ICONES[s.ton])
        else:
            st.info(texte, icon=ICONES[s.ton])
    st.caption("Ces constats décrivent le passé. Ils ne prédisent rien : ils t'aident à écrire un plan "
               "(entrée, stop, objectif) que tu respecteras ensuite.")


def _preparation(p: dict, a: dict) -> None:
    t = p["trading"]
    st.subheader("Exemple de plan chiffré")
    if a["tendance"] == "Baissière":
        st.warning("Tendance baissière : la méthode du guide n'achète pas contre la tendance de fond. "
                   "Le calcul ci-dessous est un exercice, pas une invitation à entrer.", icon=":material/block:")
    entree = a["cours"]
    if math.isnan(a["atr"]) or a["atr"] <= 0:
        st.info("Pas assez d'historique pour proposer un stop.")
        return
    stop = risque.stop_atr(entree, a["atr"], t["multiple_atr_stop"])
    if stop <= 0:
        st.info("Volatilité trop forte pour proposer un stop cohérent.")
        return
    objectif = risque.objectif_r(entree, stop, t["objectif_r"])
    frais = risque.modele_frais(t["enveloppe"], t["frais_ordre"])
    r = risque.calculer_position(t["capital"], t["risque_pct"], entree, stop, objectif, frais,
                                 t["position_max_pct"], t["fractions"], a["atr"])
    st.markdown(
        f"Avec ton capital de **{fmt.euros(t['capital'], 0)}** et **{fmt.pct(t['risque_pct'], 1, False)}** de "
        f"risque par trade, une entrée au cours actuel donnerait :\n\n"
        f"- **Stop** à {commun.prix(stop)} ({fmt.nombre(t['multiple_atr_stop'], 1)} × ATR sous l'entrée)\n"
        f"- **Objectif** à {commun.prix(objectif)} ({fmt.nombre(t['objectif_r'], 1)} fois le risque)\n"
        f"- **Quantité** : {fmt.nombre(r.quantite, 4 if t['fractions'] else 0)} titre(s), "
        f"soit {fmt.euros(r.montant_investi)}\n"
        f"- **Perte si le stop est touché** : {fmt.euros(r.perte_max)} frais compris\n"
        + (f"- **Gain à l'objectif** : {fmt.euros(r.gain_objectif)} net de frais\n" if r.gain_objectif else "")
    )
    for alerte in r.alertes:
        st.warning(alerte, icon=":material/warning:")
    st.caption("Calcul indicatif réalisé avec tes paramètres. Ajuste le stop sur la structure du graphique "
               "(sous le dernier plus bas) dans le calculateur de position.")
