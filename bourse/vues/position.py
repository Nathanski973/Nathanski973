"""Page Calculateur de position : combien acheter, et pourquoi les frais comptent autant."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from noyau import format as fmt
from noyau import risque, simulation
from vues import commun

LIMITES = {"risque": "ton risque autorisé", "capital": "ton capital disponible",
           "ligne": "la part maximale par ligne"}


def afficher() -> None:
    p = commun.parametres()
    t = p["trading"]
    commun.entete("Calculateur de position",
                  "Combien de titres acheter pour ne jamais perdre plus que prévu, frais compris.")

    saisie, resultat = st.columns([1, 1.35], gap="large")
    with saisie, st.container(border=True):
        st.markdown("**Ton compte**")
        c1, c2 = st.columns(2)
        capital = c1.number_input("Capital de trading (€)", min_value=0.0, value=float(t["capital"]), step=50.0,
                                 format="%.0f")
        risque_pct = c2.number_input("Risque par trade (%)", min_value=0.1, max_value=10.0,
                                     value=float(t["risque_pct"]), step=0.1,
                                     help="1 % est la norme prudente. Au-delà de 2 %, une série de pertes "
                                          "normale entame sérieusement le capital.")
        c3, c4 = st.columns(2)
        enveloppe = c3.segmented_control("Enveloppe", ["CTO", "PEA"], default=t["enveloppe"],
                                         help="Sur un PEA, les frais d'un ordre en ligne sont plafonnés à "
                                              "0,5 % de son montant.") or "CTO"
        frais_ordre = c4.number_input("Frais par ordre (€)", min_value=0.0, max_value=50.0,
                                      value=float(t["frais_ordre"]), step=0.5)
        st.markdown("**Le trade**")
        entree = st.number_input("Prix d'entrée (€)", min_value=0.01, value=50.0, step=0.1, format="%.2f")
        type_stop = st.segmented_control("Stop", ["Prix", "Multiple d'ATR"], default="Prix", key="type_stop") or "Prix"
        atr = None
        if type_stop == "Prix":
            stop = st.number_input("Prix du stop (€)", min_value=0.0, value=round(entree * 0.95, 2), step=0.1,
                                   format="%.2f", help="Sous le dernier plus bas significatif, là où ton "
                                                       "scénario devient faux.")
        else:
            c5, c6 = st.columns(2)
            atr = c5.number_input("ATR (€)", min_value=0.0, value=round(entree * 0.02, 2), step=0.05, format="%.2f",
                                  help="Amplitude moyenne d'une séance : la page Analyse swing l'affiche.")
            multiple = c6.number_input("Multiple", min_value=0.5, max_value=5.0,
                                       value=float(t["multiple_atr_stop"]), step=0.5)
            stop = risque.stop_atr(entree, atr, multiple)
            st.caption(f"Stop calculé : {fmt.euros(stop)}")
        multiple_r = st.slider("Objectif (multiple du risque)", 1.0, 5.0, float(t["objectif_r"]), 0.5,
                               help="2 signifie : viser un gain deux fois plus grand que la perte acceptée.")
        fractions = st.toggle("Fractions de titres", value=bool(t["fractions"]))

    with resultat:
        if risque_pct > 1:
            st.warning(f"{fmt.pct(risque_pct, 1, False)} de risque par trade : au-dessus de la règle du guide "
                       "(1 % au maximum). Utile pour comparer, pas pour trader.", icon=":material/warning:")
        try:
            objectif = risque.objectif_r(entree, stop, multiple_r) if stop < entree else None
            r = risque.calculer_position(capital, risque_pct, entree, stop, objectif,
                                         risque.modele_frais(enveloppe, frais_ordre),
                                         t["position_max_pct"], fractions, atr)
        except ValueError as exc:
            st.error(str(exc), icon=":material/error:")
            r = None
        if r is not None:
            _resultat(r, entree, stop, objectif, fractions, enveloppe, p["fiscalite"]["pfu_pct"])

    st.divider()
    _simulateur(capital, risque_pct, frais_ordre)


def _resultat(r: risque.ResultatPosition, entree: float, stop: float, objectif: float, fractions: bool,
              enveloppe: str, pfu: float) -> None:
    decimales = 4 if fractions else 0
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        c1.metric("Quantité", fmt.nombre(r.quantite, decimales))
        c2.metric("Montant investi", fmt.euros(r.montant_investi),
                  f"{fmt.pct(r.part_capital_pct, 0, False)} du capital", delta_color="off", delta_arrow="off")
        c3.metric("Perte si stop touché", fmt.euros(r.perte_max),
                  f"{fmt.pct(r.perte_max_pct_capital, 2, False)} du capital", delta_color="off", delta_arrow="off",
                  help="Frais d'achat et de vente compris. Attention : un stop n'est pas garanti en cas "
                       "d'ouverture en fort décalage (gap).")
        c4, c5, c6 = st.columns(3)
        c4.metric("Gain à l'objectif", fmt.euros(r.gain_objectif) if r.gain_objectif is not None else "—",
                  help="Net des frais d'achat et de vente, avant impôt.")
        c5.metric("Gain / risque net", fmt.nombre(r.rr_net, 2) if r.rr_net is not None else "—",
                  f"{fmt.nombre(r.rr_brut, 1)} avant frais" if r.rr_brut else None, delta_color="off",
                  delta_arrow="off")
        c6.metric("Poids des frais", fmt.pct(r.part_frais_pct, 0, False),
                  help="Part des frais d'achat et de vente dans la perte maximale. Au-delà de 20 %, "
                       "ils mangent l'essentiel de l'avantage d'une méthode.")
    if r.quantite:
        texte = (f"**Les ordres à passer :** achat à cours limité de {fmt.nombre(r.quantite, decimales)} "
                 f"titre(s) à {fmt.euros(entree)}, puis un ordre stop de vente à {fmt.euros(stop)}. "
                 f"Objectif : {fmt.euros(objectif)}. Point mort (frais couverts) : {fmt.euros(r.point_mort)}.")
        st.markdown(texte)
        st.caption(f"Position limitée par {LIMITES[r.limite_par]}.")
        if enveloppe == "CTO" and r.gain_objectif and r.gain_objectif > 0:
            net = r.gain_objectif * (1 - pfu / 100)
            st.caption(f"Sur un compte-titres, ce gain serait imposé à la flat tax ({fmt.pct(pfu, 1, False)}) : "
                       f"environ {fmt.euros(net)} après impôt.")
    for alerte in r.alertes:
        st.warning(alerte, icon=":material/warning:")


def _simulateur(capital: float, risque_pct: float, frais_ordre: float) -> None:
    st.subheader("Pourquoi les frais comptent autant")
    st.markdown("Une méthode de trading se juge sur son **espérance** : ce qu'elle rapporte en moyenne par "
                "trade, exprimé en multiples du risque (R). Les frais se paient à chaque trade, qu'il gagne ou "
                "qu'il perde, et pèsent d'autant plus que le risque par trade est petit.")
    c1, c2, c3, c4 = st.columns(4)
    taux = c1.slider("Trades gagnants (%)", 20, 80, 45, help="Entre 35 et 55 % pour la plupart des méthodes "
                                                            "de swing réalistes.")
    ratio = c2.slider("Gain moyen / perte moyenne", 0.5, 4.0, 2.0, 0.1)
    n_trades = c3.slider("Nombre de trades", 20, 300, 100, 10)
    frais_ar = c4.number_input("Frais aller-retour (€)", min_value=0.0, value=float(2 * frais_ordre), step=0.5)
    if capital <= 0:
        st.info("Indique un capital de trading pour lancer la simulation.")
        return
    sim = simulation.simuler_trades(capital, risque_pct, taux, ratio, n_trades, frais_ar)
    brute = risque.esperance_r(taux, ratio)
    nette = risque.esperance_r(taux, ratio, sim["frais_r"])
    minimum = risque.taux_reussite_minimal(ratio, sim["frais_r"])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Espérance avant frais", f"{fmt.nombre(brute, 2, signe=True)} R")
    m2.metric("Frais par trade", f"{fmt.nombre(sim['frais_r'], 2)} R",
              help=f"{fmt.euros(frais_ar)} de frais pour {fmt.euros(capital * risque_pct / 100)} de risque.")
    m3.metric("Espérance après frais", f"{fmt.nombre(nette, 2, signe=True)} R")
    m4.metric("Taux de réussite minimal", fmt.pct(minimum, 0, False),
              help="En dessous, la méthode perd de l'argent, frais compris.")
    if nette <= 0:
        st.error(f"Avec ces hypothèses, la méthode **perd de l'argent** : les frais ({fmt.nombre(sim['frais_r'], 2)} R "
                 "par trade) effacent l'avantage. Solutions : un capital de trading plus grand, moins de trades, "
                 "ou rester en mode papier en attendant.", icon=":material/money_off:")

    courbes = sim["courbes"]
    x = np.arange(courbes.shape[1])
    fig = go.Figure()
    for i in range(min(40, courbes.shape[0])):
        fig.add_trace(go.Scatter(x=x, y=courbes[i], mode="lines", line=dict(width=1, color="rgba(140,140,140,0.35)"),
                                 hoverinfo="skip", showlegend=i == 0, name="Trajectoires possibles"))
    fig.add_trace(go.Scatter(x=x, y=np.median(courbes, axis=0), mode="lines", name="Trajectoire médiane",
                             line=dict(width=2, color=commun.palette()[0]),
                             hovertemplate="Trade %{x} : %{y:,.0f} €<extra></extra>"))
    fig.add_hline(y=capital, line=dict(width=1, color=commun.GRIS))
    fig.update_xaxes(title_text="Nombre de trades")
    fig.update_yaxes(title_text="Capital (€)")
    commun.mise_en_page(fig, 380, f"Simulation : {courbes.shape[0]} séries de {n_trades} trades tirées au hasard")
    st.plotly_chart(fig)
    st.caption(f"Sur {courbes.shape[0]} trajectoires simulées : {fmt.pct(sim['proba_perte'] * 100, 0, False)} finissent "
               f"sous le capital de départ ; la pire baisse en cours de route est de "
               f"{fmt.pct(sim['baisse_max_mediane_pct'], 0, False)} en médiane. Même une méthode gagnante traverse "
               "de longues séries de pertes : c'est pour cela que le risque par trade reste petit.")
