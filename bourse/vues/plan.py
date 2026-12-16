"""Page Plan d'investissement : répartir l'épargne du mois et projeter le long terme."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from noyau import format as fmt
from noyau import simulation
from vues import commun


def afficher() -> None:
    p = commun.parametres()
    commun.entete("Plan d'investissement",
                  "Répartir l'épargne du mois, puis voir ce que donne la régularité sur des années.")
    onglets = st.tabs(["Répartition du mois", "Projection", "Dispersion des résultats", "Commencer tôt",
                       "Poids des frais"])
    with onglets[0]:
        versement_etf = _repartition(p)
    with onglets[1]:
        _projection(p, versement_etf)
    with onglets[2]:
        _monte_carlo(versement_etf)
    with onglets[3]:
        _commencer_tot(versement_etf)
    with onglets[4]:
        _frais(versement_etf)


def _repartition(p: dict) -> float:
    profil = p["profil"]
    c1, c2, c3, c4 = st.columns(4)
    budget = c1.number_input("Épargne disponible par mois (€)", min_value=0.0, value=float(profil["budget_mensuel"]),
                             step=10.0, format="%.0f")
    cible = c2.number_input("Épargne de précaution visée (€)", min_value=0.0,
                            value=float(profil["precaution_cible"]), step=100.0, format="%.0f",
                            help="Environ 3 mois de dépenses courantes, sur un livret disponible à tout moment.")
    actuelle = c3.number_input("Déjà sur un livret (€)", min_value=0.0, value=float(profil["precaution_actuelle"]),
                               step=50.0, format="%.0f")
    part = c4.number_input("Part pour le trading (%)", min_value=0.0, max_value=20.0,
                           value=float(min(profil["part_trading_pct"], 20.0)), step=5.0, format="%.0f",
                           help="Plafonnée à 20 %. Ne s'applique qu'une fois l'épargne de précaution constituée.")
    rep = simulation.repartition_mensuelle(budget, cible, actuelle, part)

    with st.container(border=True):
        m1, m2, m3 = st.columns(3)
        m1.metric("Livret (précaution)", fmt.euros(rep["livret"], 0), help="LEP si tu y as droit, sinon Livret A.")
        m2.metric("ETF monde (cœur)", fmt.euros(rep["etf"], 0),
                  help="Plan d'investissement programmé : gratuit chez Trade Republic.")
        m3.metric("Trading (satellite)", fmt.euros(rep["trading"], 0))
        if rep["phase"] == 1:
            avancement = actuelle / cible if cible else 1.0
            st.progress(min(avancement, 1.0),
                        text=f"Épargne de précaution : {fmt.euros(actuelle, 0)} sur {fmt.euros(cible, 0)}")
            delai = f" Encore environ {rep['mois_restants']} mois à ce rythme." if rep["mois_restants"] else ""
            st.markdown(
                f"**Phase 1 : construire le matelas.**{delai} En attendant :\n"
                "- ouvre ton PEA dès maintenant, même avec quelques euros : le compteur des 5 ans démarre "
                "à l'ouverture ;\n"
                "- mets en place le plan d'investissement mensuel sur un ETF monde ;\n"
                "- le trading se pratique **en mode papier** (journal, compte « Papier »)."
            )
        else:
            st.markdown(
                "**Phase 2 : matelas constitué.** Le plan d'investissement mensuel tourne en automatique ; "
                f"{fmt.euros(rep['trading'], 0)} par mois alimentent ton capital de trading, plafonné à "
                f"{fmt.pct(rep['part_trading_retenue'], 0, False)} du budget."
            )
    st.caption("Livret A et LDDS : 1,7 % depuis le 1er août 2026. LEP : 2,5 %, réservé aux revenus modestes "
               "et impossible si tu es rattaché au foyer fiscal de tes parents. Taux révisés en février et en août.")

    if st.button("Enregistrer ces montants dans mes paramètres", icon=":material/save:"):
        p["profil"].update({"budget_mensuel": budget, "precaution_cible": cible, "precaution_actuelle": actuelle,
                            "part_trading_pct": part})
        commun.enregistrer_parametres(p)
        commun.flash("Paramètres enregistrés.")
        st.rerun()
    return rep["etf"] if rep["etf"] > 0 else budget


def _projection(p: dict, versement_defaut: float) -> None:
    c1, c2, c3 = st.columns(3)
    versement = c1.number_input("Versement mensuel (€)", min_value=0.0, value=float(round(versement_defaut)),
                                step=10.0, format="%.0f", key="proj_versement")
    annees = c2.slider("Durée (années)", 1, 45, 20, key="proj_annees")
    enveloppe = c3.segmented_control("Enveloppe", ["PEA", "CTO"], default="PEA", key="proj_env") or "PEA"
    c4, c5, c6, c7 = st.columns(4)
    pessimiste = c4.number_input("Scénario prudent (%/an)", value=3.0, step=0.5, format="%.1f")
    central = c5.number_input("Scénario central (%/an)", value=6.0, step=0.5, format="%.1f")
    optimiste = c6.number_input("Scénario favorable (%/an)", value=8.0, step=0.5, format="%.1f")
    frais = c7.number_input("Frais annuels de l'ETF (%)", min_value=0.0, value=0.2, step=0.05)
    inflation = st.slider("Inflation supposée (%/an)", 0.0, 5.0, 2.0, 0.5,
                          help="Pour exprimer le résultat en euros d'aujourd'hui.")

    fiscalite = p["fiscalite"]
    pal = commun.palette()
    fig = go.Figure()
    lignes = []
    for (nom, taux), couleur in zip((("Prudent", pessimiste), ("Central", central), ("Favorable", optimiste)), pal):
        df = simulation.projeter_dca(versement, annees, taux, frais, inflation_pct=inflation)
        fin = df.iloc[-1]
        impot = simulation.impot_plus_value(fin["valeur"], fin["verse"], enveloppe, annees, fiscalite["pfu_pct"],
                                            fiscalite["prelevements_sociaux_pct"])
        lignes.append({"Scénario": f"{nom} ({fmt.pct(taux, 1, False)}/an)", "Versé": fin["verse"],
                       "Valeur finale": fin["valeur"], "En euros d'aujourd'hui": fin["valeur_reelle"],
                       "Impôt à la sortie": impot, "Net après impôt": fin["valeur"] - impot})
        fig.add_trace(go.Scatter(x=df["annee"], y=df["valeur"], mode="lines", name=f"{nom} ({fmt.pct(taux, 1, False)})",
                                 line=dict(width=2, color=couleur),
                                 hovertemplate=f"{nom} : %{{y:,.0f}} €<extra></extra>"))
    verse = simulation.projeter_dca(versement, annees, 0, 0)
    fig.add_trace(go.Scatter(x=verse["annee"], y=verse["verse"], mode="lines", name="Total versé",
                             line=dict(width=2, color=commun.GRIS), hovertemplate="Versé : %{y:,.0f} €<extra></extra>"))
    fig.update_xaxes(title_text="Années")
    fig.update_yaxes(title_text="€")
    commun.mise_en_page(fig, 400, f"{fmt.euros(versement, 0)} par mois pendant {annees} ans")
    st.plotly_chart(fig)
    tableau = pd.DataFrame(lignes)
    st.dataframe(tableau.style.format({c: (lambda v: fmt.euros(v, 0)) for c in tableau.columns if c != "Scénario"}),
                 hide_index=True)
    regle = ("PEA de plus de 5 ans : seuls les prélèvements sociaux (18,6 %) touchent les gains."
             if enveloppe == "PEA" and annees >= 5 else
             "Flat tax de 31,4 % sur les gains (compte-titres, ou PEA de moins de 5 ans).")
    st.caption(f"{regle} Les rendements sont des hypothèses : sur 20 ans, les actions mondiales ont connu des "
               "années à -40 % comme à +30 %. Seule la régularité est sous ton contrôle.")


def _monte_carlo(versement_defaut: float) -> None:
    c1, c2, c3, c4 = st.columns(4)
    versement = c1.number_input("Versement mensuel (€)", min_value=0.0, value=float(round(versement_defaut)),
                                step=10.0, format="%.0f", key="mc_versement")
    annees = c2.slider("Durée (années)", 1, 45, 20, key="mc_annees")
    rendement = c3.number_input("Rendement moyen (%/an)", value=6.0, step=0.5, format="%.1f", key="mc_rendement")
    volatilite = c4.number_input("Volatilité (%/an)", min_value=0.0, value=15.0, step=1.0, format="%.0f",
                                 help="Environ 15 % pour un ETF actions monde.")
    res = simulation.monte_carlo_dca(versement, annees, rendement, volatilite)
    tableau = res["tableau"]
    fig = go.Figure()
    bande = [("p10", "p90", "rgba(37,125,224,0.15)", "8 trajectoires sur 10"),
             ("p25", "p75", "rgba(37,125,224,0.30)", "1 trajectoire sur 2")]
    for bas, haut, couleur, nom in bande:
        fig.add_trace(go.Scatter(x=tableau["annee"], y=tableau[haut], mode="lines", line=dict(width=0),
                                 showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=tableau["annee"], y=tableau[bas], mode="lines", line=dict(width=0),
                                 fill="tonexty", fillcolor=couleur, name=nom, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=tableau["annee"], y=tableau["p50"], mode="lines", name="Médiane",
                             line=dict(width=2, color=commun.BLEUS["fonce"]),
                             hovertemplate="Médiane : %{y:,.0f} €<extra></extra>"))
    fig.add_trace(go.Scatter(x=tableau["annee"], y=tableau["verse"], mode="lines", name="Total versé",
                             line=dict(width=2, color=commun.GRIS), hovertemplate="Versé : %{y:,.0f} €<extra></extra>"))
    fig.update_xaxes(title_text="Années")
    fig.update_yaxes(title_text="€")
    commun.mise_en_page(fig, 420, "Simulation de 2 000 trajectoires de marché")
    st.plotly_chart(fig)
    m1, m2, m3 = st.columns(3)
    m1.metric("Résultat médian", fmt.euros(res["mediane"], 0), help="Une trajectoire sur deux fait mieux.")
    m2.metric("1 chance sur 10 de finir sous", fmt.euros(res["p10"], 0))
    m3.metric("Risque de finir sous le total versé", fmt.pct(res["proba_perte"] * 100, 0, False),
              help=f"Total versé : {fmt.euros(res['verse_total'], 0)}.")
    st.caption("Modèle simplifié (rendements mensuels log-normaux). Les vrais marchés connaissent des krachs plus "
               "brutaux : la fourchette basse est plutôt optimiste. Plus la durée s'allonge, plus le risque de "
               "finir sous le total versé diminue, sans jamais tomber à zéro.")


def _commencer_tot(versement_defaut: float) -> None:
    c1, c2, c3 = st.columns(3)
    age = c1.number_input("Ton âge aujourd'hui", min_value=15, max_value=70, value=20, step=1)
    age_fin = c2.number_input("Âge à l'arrivée", min_value=30, max_value=90, value=60, step=1)
    versement = c3.number_input("Versement mensuel (€)", min_value=0.0, value=float(round(versement_defaut)),
                                step=10.0, format="%.0f", key="tot_versement")
    rendement = st.slider("Rendement supposé (%/an)", 0.0, 10.0, 6.0, 0.5, key="tot_rendement")
    ages = [a for a in (age, age + 5, age + 10, age + 15) if a < age_fin]
    if not ages:
        st.info("L'âge d'arrivée doit être supérieur à ton âge actuel.")
        return
    df = simulation.effet_du_temps(versement, ages, int(age_fin), rendement)
    etiquettes = [f"Départ à {a} ans" for a in df["age_debut"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=etiquettes, y=df["verse"], name="Total versé", marker_color=commun.GRIS,
                         hovertemplate="Versé : %{y:,.0f} €<extra></extra>"))
    fig.add_trace(go.Bar(x=etiquettes, y=df["gains"], name="Gains des intérêts composés",
                         marker_color=commun.palette()[0], hovertemplate="Gains : %{y:,.0f} €<extra></extra>",
                         text=[fmt.euros(v, 0) for v in df["valeur"]], textposition="outside"))
    fig.update_layout(barmode="stack", bargap=0.45)
    commun.mise_en_page(fig, 420, f"{fmt.euros(versement, 0)} par mois jusqu'à {int(age_fin)} ans")
    fig.update_layout(hovermode="closest")
    st.plotly_chart(fig)
    if len(df) >= 2:
        perte = df.iloc[0]["valeur"] - df.iloc[1]["valeur"]
        effort = df.iloc[0]["verse"] - df.iloc[1]["verse"]
        st.markdown(f"Attendre 5 ans coûte **{fmt.euros(perte, 0)}** à l'arrivée, pour seulement "
                    f"{fmt.euros(effort, 0)} de versements en moins. Ton intuition est juste : le temps est le "
                    "facteur que l'argent ne peut pas racheter.")


def _frais(versement_defaut: float) -> None:
    c1, c2, c3 = st.columns(3)
    versement = c1.number_input("Versement mensuel (€)", min_value=0.0, value=float(round(versement_defaut)),
                                step=10.0, format="%.0f", key="frais_versement")
    annees = c2.slider("Durée (années)", 1, 45, 20, key="frais_annees")
    rendement = c3.number_input("Rendement avant frais (%/an)", value=6.0, step=0.5, format="%.1f", key="frais_rendement")
    df = simulation.impact_frais(versement, annees, rendement)
    etiquettes = [f"{fmt.pct(f, 1, False)} de frais/an" for f in df["frais_pct"]]
    fig = go.Figure(go.Bar(x=etiquettes, y=df["valeur"], marker_color=commun.palette()[0],
                           text=[fmt.euros(v, 0) for v in df["valeur"]], textposition="outside",
                           hovertemplate="%{x} : %{y:,.0f} €<extra></extra>", name="Valeur finale"))
    fig.update_layout(bargap=0.45, showlegend=False)
    commun.mise_en_page(fig, 380, f"Valeur après {annees} ans selon les frais annuels")
    fig.update_layout(hovermode="closest")
    st.plotly_chart(fig)
    ecart = df.iloc[-1]["manque_a_gagner"]
    st.markdown(
        f"Un fonds à 2 % de frais par an coûte **{fmt.euros(ecart, 0)}** de plus qu'un ETF à 0,2 % sur {annees} ans.\n\n"
        "**Chez Trade Republic :** le plan d'investissement programmé est gratuit, alors qu'un ordre manuel "
        "coûte 1 €, soit 2 % d'un achat de 50 €. Pour le cœur du portefeuille, utilise le plan programmé."
    )
