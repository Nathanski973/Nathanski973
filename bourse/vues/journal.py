"""Page Journal de trading : noter chaque trade et regarder les chiffres en face."""

from __future__ import annotations

import math
from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from noyau import format as fmt
from noyau import journal as jr
from noyau import risque
from vues import commun

NIVEAUX = {"info": st.info, "erreur": st.error, "avertissement": st.warning, "succes": st.success}


def afficher() -> None:
    p = commun.parametres()
    commun.entete("Journal de trading", "Chaque trade noté, gagnant ou perdant. C'est ici que se juge une méthode.")
    df = jr.charger_journal()

    compte = st.segmented_control("Compte", ["Tous", "Papier", "Réel"], default="Tous", key="compte_journal") or "Tous"
    filtre = None if compte == "Tous" else compte
    stats = jr.statistiques(df, filtre)
    _statistiques(stats)
    niveau, message = jr.verdict(stats)
    NIVEAUX[niveau](message)
    _graphiques(df, filtre)

    onglets = st.tabs(["Nouveau trade", "Clôturer un trade", "Historique", "Exporter"])
    with onglets[0]:
        _nouveau(df, p)
    with onglets[1]:
        _cloturer(df, p)
    with onglets[2]:
        _historique(df, filtre)
    with onglets[3]:
        st.download_button("Télécharger le journal (CSV pour Excel)", jr.export_excel(df),
                           file_name=f"journal-trading-{date.today():%Y-%m-%d}.csv", mime="text/csv",
                           icon=":material/download:", disabled=df.empty)
        st.caption(f"Le journal est enregistré sur ton ordinateur : {jr.fichier_journal()}. "
                   "Il n'est jamais envoyé sur internet ni sur GitHub.")


def _statistiques(s: dict) -> None:
    n = s.get("n_trades", 0)
    with st.container(border=True):
        c = st.columns(4)
        c[0].metric("Trades clôturés", n, f"{s.get('n_ouverts', 0)} en cours", delta_color="off", delta_arrow="off")
        c[1].metric("Taux de réussite", fmt.pct(s.get("taux_reussite"), 0, False))
        c[2].metric("Espérance par trade", fmt.euros(s.get("esperance"), signe=True),
                    f"{fmt.nombre(s.get('esperance_r'), 2, signe=True)} R" if n else None, delta_color="off",
                    delta_arrow="off", help="Gain moyen par trade, frais compris. Négative = la méthode perd.")
        facteur = s.get("facteur_profit")
        c[3].metric("Facteur de profit", "∞" if facteur == math.inf else fmt.nombre(facteur, 2),
                    help="Somme des gains divisée par la somme des pertes. Au-dessus de 1,5 : solide.")
        c = st.columns(4)
        c[0].metric("Résultat net", fmt.euros(s.get("resultat_net"), signe=True))
        c[1].metric("Frais payés", fmt.euros(s.get("frais_totaux")))
        c[2].metric("Pire série de pertes", s.get("pire_serie", "—"), help="Nombre de pertes d'affilée.")
        c[3].metric("Baisse maximale", fmt.euros(s.get("baisse_max")),
                    help="Plus forte chute du résultat cumulé depuis un sommet.")


def _graphiques(df: pd.DataFrame, compte: str | None) -> None:
    courbe = jr.courbe_resultats(df, compte)
    if courbe.empty:
        return
    gauche, droite = st.columns(2)
    fig = go.Figure(go.Scatter(x=list(range(1, len(courbe) + 1)), y=courbe["cumul"], mode="lines+markers",
                               line=dict(width=2, color=commun.palette()[0]), marker=dict(size=8),
                               customdata=courbe[["ticker"]].values, name="Résultat cumulé",
                               hovertemplate="Trade %{x} (%{customdata[0]}) : %{y:,.2f} €<extra></extra>"))
    fig.add_hline(y=0, line=dict(width=1, color=commun.GRIS))
    fig.update_xaxes(title_text="Trades clôturés", dtick=1 if len(courbe) <= 20 else None)
    commun.mise_en_page(fig, 320, "Résultat cumulé, frais compris (€)")
    fig.update_layout(hovermode="closest", showlegend=False)
    gauche.plotly_chart(fig)

    r = jr.enrichir(df)
    if compte:
        r = r[r["compte"] == compte]
    multiples = r.loc[r["statut"] == "Clôturé", "r_multiple"].dropna()
    if not multiples.empty:
        fig2 = go.Figure(go.Histogram(x=multiples, xbins=dict(size=0.5), marker_color=commun.palette()[0],
                                      marker_line=dict(width=2, color="rgba(0,0,0,0)"), name="Trades",
                                      hovertemplate="%{x} R : %{y} trade(s)<extra></extra>"))
        fig2.add_vline(x=0, line=dict(width=1, color=commun.GRIS))
        fig2.update_xaxes(title_text="Résultat en multiples du risque initial (R)")
        fig2.update_yaxes(title_text="Trades")
        commun.mise_en_page(fig2, 320, "Répartition des résultats")
        fig2.update_layout(hovermode="closest", showlegend=False, bargap=0.1)
        droite.plotly_chart(fig2)


def _nouveau(df: pd.DataFrame, p: dict) -> None:
    t = p["trading"]
    with st.form("nouveau_trade", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        compte = c1.selectbox("Compte", jr.COMPTES, help="Commence en « Papier » : trades fictifs, notés comme "
                                                         "s'ils étaient réels.")
        enveloppe = c2.selectbox("Enveloppe", jr.ENVELOPPES, index=jr.ENVELOPPES.index(t["enveloppe"])
                                 if t["enveloppe"] in jr.ENVELOPPES else 0)
        setup = c3.selectbox("Configuration", jr.SETUPS)
        ticker = c1.text_input("Symbole", placeholder="ex. AI.PA")
        nom = c2.text_input("Nom (facultatif)")
        date_entree = c3.date_input("Date d'entrée", value=date.today(), format="DD/MM/YYYY")
        prix = c1.number_input("Prix d'entrée (€)", min_value=0.0, step=0.01, format="%.2f")
        quantite = c2.number_input("Quantité", min_value=0.0, step=1.0)
        stop = c3.number_input("Stop initial (€)", min_value=0.0, step=0.01, format="%.2f")
        objectif = c1.number_input("Objectif (€, 0 si aucun)", min_value=0.0, step=0.01, format="%.2f")
        frais_defaut = risque.modele_frais(t["enveloppe"], t["frais_ordre"]).fixe
        frais = c2.number_input("Frais d'achat (€)", min_value=0.0, value=float(frais_defaut), step=0.1)
        commentaire = st.text_area("Pourquoi ce trade ?", placeholder="Configuration, contexte de marché, "
                                                                      "ce qui invaliderait le scénario…")
        envoye = st.form_submit_button("Enregistrer le trade", type="primary", icon=":material/add:")
    if envoye:
        try:
            nouveau = jr.ajouter_trade(df, compte=compte, enveloppe=enveloppe, ticker=ticker, nom=nom, setup=setup,
                                       date_entree=date_entree, prix_entree=prix, quantite=quantite,
                                       stop_initial=stop, objectif=objectif or None, frais_entree=frais,
                                       commentaire=commentaire)
        except ValueError as exc:
            st.error(str(exc), icon=":material/error:")
            return
        jr.sauvegarder_journal(nouveau)
        commun.flash(f"Trade sur {ticker.strip().upper()} enregistré.")
        st.rerun()


def _cloturer(df: pd.DataFrame, p: dict) -> None:
    ouverts = jr.enrichir(df)
    ouverts = ouverts[ouverts["statut"] == "Ouvert"]
    if ouverts.empty:
        st.info("Aucun trade en cours.")
        return
    libelles = {int(l["id"]): f"#{int(l['id'])} · {l['ticker']} · {fmt.nombre(l['quantite'], 4).rstrip('0').rstrip(',')} "
                              f"titre(s) à {fmt.euros(l['prix_entree'])} ({l['compte']})"
                for _, l in ouverts.iterrows()}
    with st.form("cloturer_trade"):
        identifiant = st.selectbox("Trade", list(libelles), format_func=libelles.get)
        c1, c2, c3 = st.columns(3)
        date_sortie = c1.date_input("Date de sortie", value=date.today(), format="DD/MM/YYYY")
        prix = c2.number_input("Prix de sortie (€)", min_value=0.0, step=0.01, format="%.2f")
        frais = c3.number_input("Frais de vente (€)", min_value=0.0, value=float(p["trading"]["frais_ordre"]),
                                step=0.1)
        motif = c1.selectbox("Motif", jr.MOTIFS)
        discipline = c2.slider("Plan respecté ?", 1, 5, 5, help="1 : pas du tout. 5 : à la lettre. "
                                                               "Sois honnête, personne d'autre ne lit ce journal.")
        envoye = st.form_submit_button("Clôturer", type="primary", icon=":material/done:")
    if envoye:
        try:
            nouveau = jr.cloturer_trade(df, identifiant, date_sortie=date_sortie, prix_sortie=prix,
                                        frais_sortie=frais, motif=motif, discipline=discipline)
        except ValueError as exc:
            st.error(str(exc), icon=":material/error:")
            return
        jr.sauvegarder_journal(nouveau)
        commun.flash("Trade clôturé.")
        st.rerun()


def _historique(df: pd.DataFrame, compte: str | None) -> None:
    if df.empty:
        st.info("Le journal est vide.")
        return
    vue = jr.enrichir(df)
    if compte:
        vue = vue[vue["compte"] == compte]
    colonnes = {"id": "N°", "statut": "Statut", "compte": "Compte", "ticker": "Symbole", "setup": "Configuration",
                "date_entree": "Entrée le", "prix_entree": "Prix d'entrée", "quantite": "Quantité",
                "date_sortie": "Sortie le", "prix_sortie": "Prix de sortie", "pnl_net": "Résultat net",
                "r_multiple": "R", "duree_jours": "Jours", "motif_sortie": "Motif"}
    st.dataframe(
        vue[list(colonnes)].rename(columns=colonnes).sort_values("N°", ascending=False),
        hide_index=True,
        column_config={
            "Entrée le": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Sortie le": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Prix d'entrée": st.column_config.NumberColumn(format="localized"),
            "Prix de sortie": st.column_config.NumberColumn(format="localized"),
            "Résultat net": st.column_config.NumberColumn(format="euro"),
            "R": st.column_config.NumberColumn(format="%.2f"),
        },
    )
    with st.expander("Corriger ou supprimer des lignes"):
        st.caption("Modifie directement les cellules, ou sélectionne des lignes et supprime-les, puis enregistre.")
        edite = st.data_editor(
            df, num_rows="dynamic", hide_index=True, key="editeur_journal",
            column_config={
                "id": st.column_config.NumberColumn("N°", disabled=True),
                "compte": st.column_config.SelectboxColumn(options=jr.COMPTES),
                "enveloppe": st.column_config.SelectboxColumn(options=jr.ENVELOPPES),
                "setup": st.column_config.SelectboxColumn(options=jr.SETUPS),
                "motif_sortie": st.column_config.SelectboxColumn(options=[""] + jr.MOTIFS),
                "date_entree": st.column_config.DateColumn(format="DD/MM/YYYY"),
                "date_sortie": st.column_config.DateColumn(format="DD/MM/YYYY"),
            },
        )
        if st.button("Enregistrer les corrections", icon=":material/save:"):
            jr.sauvegarder_journal(edite)
            commun.flash("Journal mis à jour.")
            st.rerun()
