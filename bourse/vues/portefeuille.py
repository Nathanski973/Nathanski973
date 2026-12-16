"""Page Portefeuille : ce que tu détiens, ce que ça vaut, et l'équilibre cœur / satellite."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from noyau import format as fmt
from noyau import portefeuille as pf
from vues import commun

ORDRE = ["Précaution", "Cœur", "Satellite"]


def afficher() -> None:
    p = commun.parametres()
    commun.entete("Portefeuille", "Tes positions, leur valeur actuelle et la répartition entre placement "
                                  "de long terme et trading.")
    commun.bandeau_demo()
    df = pf.charger_portefeuille()

    with st.expander("Saisir ou modifier mes positions", expanded=df.empty):
        st.caption("Une ligne par position. PRU = prix de revient unitaire, en euros, tel que l'affiche "
                   "Trade Republic. Pour un livret : symbole vide, quantité 1, PRU = solde.")
        edite = st.data_editor(
            df, num_rows="dynamic", hide_index=True, key="editeur_portefeuille",
            column_config={
                "ticker": st.column_config.TextColumn("Symbole", help="Symbole Yahoo, ex. DCAM.PA"),
                "nom": st.column_config.TextColumn("Nom"),
                "enveloppe": st.column_config.SelectboxColumn("Enveloppe", options=pf.ENVELOPPES),
                "categorie": st.column_config.SelectboxColumn("Catégorie", options=pf.CATEGORIES,
                                                              help="Cœur : ETF long terme. Satellite : trading."),
                "quantite": st.column_config.NumberColumn("Quantité", min_value=0.0, format="localized"),
                "pru": st.column_config.NumberColumn("PRU (€)", min_value=0.0, format="localized"),
                "devise": st.column_config.SelectboxColumn("Devise de cotation", options=pf.DEVISES),
            },
        )
        if st.button("Enregistrer le portefeuille", icon=":material/save:"):
            pf.sauvegarder_portefeuille(edite)
            commun.flash("Portefeuille enregistré.")
            st.rerun()

    if df.empty:
        st.info("Ton portefeuille est vide. Ajoute tes positions ci-dessus pour suivre leur valeur.")
        return

    symboles = [t for t in df["ticker"] if t]
    cours, _ = commun.cours(symboles + ["EURUSD=X"]) if symboles else ({}, [])
    derniers = {t: float(c["Close"].iloc[-1]) for t, c in cours.items()}
    detail, resume = pf.valoriser(df, derniers, derniers.get("EURUSD=X"))

    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Valeur totale", fmt.euros(resume["valeur_totale"], 0))
        c2.metric("Total investi", fmt.euros(resume["investi_total"], 0))
        pv = resume["plus_value_totale"]
        base = resume["investi_total"]
        c3.metric("Plus-value latente", fmt.euros(pv, 0, signe=True),
                  fmt.pct(pv / base * 100) if base else None, delta_arrow="off")

    _repartition(resume, p)

    # Valeurs déjà mises en forme : st.dataframe afficherait « None » pour un livret sans cours.
    vue = pd.DataFrame({
        "Nom": detail["nom"], "Symbole": detail["ticker"], "Enveloppe": detail["enveloppe"],
        "Catégorie": detail["categorie"],
        "Quantité": detail["quantite"].map(lambda v: fmt.nombre(v, 4).rstrip("0").rstrip(",")),
        "PRU": detail["pru"].map(commun.prix),
        "Cours": detail["cours"].map(commun.prix),
        "Valeur (€)": detail["valeur"].map(fmt.euros),
        "Plus-value (€)": detail["plus_value"].map(lambda v: fmt.euros(v, signe=True)),
        "Plus-value (%)": detail["plus_value_pct"].map(fmt.pct),
        "Poids": detail["poids_pct"].map(lambda v: fmt.pct(v, 1, False)),
        "État": detail["statut"],
    })
    couleurs = detail["plus_value_pct"].map(commun.style_variation).to_numpy()
    nombres = ["Quantité", "PRU", "Cours", "Valeur (€)", "Plus-value (€)", "Plus-value (%)", "Poids"]
    st.dataframe(
        vue.style.apply(lambda _: couleurs, subset=["Plus-value (%)"]),
        hide_index=True,
        column_config={c: st.column_config.TextColumn(alignment="right") for c in nombres},
    )
    if resume["lignes_sans_cours"]:
        st.caption("Certaines lignes n'ont pas de cours : vérifie leur symbole. Leur valeur n'est pas comptée.")


def _repartition(resume: dict, p: dict) -> None:
    par_categorie = resume["par_categorie"]
    total = sum(par_categorie.values())
    if total <= 0:
        return
    categories = [c for c in ORDRE if c in par_categorie] + sorted(set(par_categorie) - set(ORDRE))
    couleurs = {"Précaution": commun.GRIS, "Cœur": commun.palette()[0], "Satellite": commun.palette()[1]}
    fig = go.Figure()
    for categorie in categories:
        part = par_categorie[categorie] / total * 100
        fig.add_trace(go.Bar(
            y=["Répartition"], x=[part], orientation="h", name=categorie,
            marker=dict(color=couleurs.get(categorie, commun.palette()[2]), line=dict(width=2, color="rgba(0,0,0,0)")),
            text=f"{categorie} {fmt.pct(part, 0, False)}", textposition="inside", insidetextanchor="middle",
            # Encre sombre : meilleur contraste que le blanc sur le gris, le bleu et l'orange de la palette.
            insidetextfont=dict(color="#1a1a1a"),
            hovertemplate=f"{categorie} : {fmt.euros(par_categorie[categorie], 0)} ({fmt.pct(part, 1, False)})<extra></extra>",
        ))
    fig.update_layout(barmode="stack", showlegend=False, hovermode="closest")
    fig.update_xaxes(visible=False, range=[0, 100])
    fig.update_yaxes(visible=False)
    commun.mise_en_page(fig, 130)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig)

    investi = par_categorie.get("Cœur", 0) + par_categorie.get("Satellite", 0)
    if investi > 0:
        satellite = par_categorie.get("Satellite", 0) / investi * 100
        cible = min(float(p["profil"]["part_trading_pct"]), 20.0)
        if satellite > cible + 5:
            st.warning(f"Le satellite (trading) pèse {fmt.pct(satellite, 0, False)} de tes placements en bourse, au-delà de ta cible de "
                       f"{fmt.pct(cible, 0, False)}. Ne renforce pas le satellite : laisse le plan mensuel "
                       "rééquilibrer le cœur.", icon=":material/balance:")
        else:
            st.caption(f"Le satellite (trading) pèse {fmt.pct(satellite, 0, False)} de tes placements en bourse (cible : "
                       f"{fmt.pct(cible, 0, False)} au maximum).")
