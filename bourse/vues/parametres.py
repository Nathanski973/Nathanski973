"""Page Paramètres : profil, règles de trading, fiscalité et listes de suivi."""

from __future__ import annotations

import copy

import pandas as pd
import streamlit as st

from noyau import config
from vues import commun

FUSEAUX = ["America/Cayenne", "America/Martinique", "America/Guadeloupe", "Indian/Reunion", "Indian/Mayotte",
           "Pacific/Noumea", "Pacific/Tahiti", "Europe/Paris"]


def _liste(titre: str, cle: str, lignes: list[dict]) -> pd.DataFrame:
    st.markdown(f"**{titre}**")
    return st.data_editor(
        pd.DataFrame(lignes, columns=["ticker", "nom", "categorie"]), num_rows="dynamic", hide_index=True, key=cle,
        column_config={
            "ticker": st.column_config.TextColumn("Symbole Yahoo", required=True),
            "nom": st.column_config.TextColumn("Nom affiché"),
            "categorie": st.column_config.TextColumn("Catégorie"),
        },
    )


def afficher() -> None:
    p = copy.deepcopy(commun.parametres())
    commun.entete("Paramètres", "Tes réglages restent sur ton ordinateur, dans le dossier data/.")
    profil, trading = p["profil"], p["trading"]

    with st.form("formulaire_parametres"):
        st.subheader("Profil d'épargne")
        c = st.columns(4)
        profil["budget_mensuel"] = c[0].number_input("Épargne mensuelle (€)", min_value=0.0,
                                                     value=float(profil["budget_mensuel"]), step=10.0,
                                                     format="%.0f")
        profil["part_trading_pct"] = c[1].number_input("Part trading (%)", min_value=0.0, max_value=20.0,
                                                       value=float(min(profil["part_trading_pct"], 20.0)), step=5.0,
                                                       format="%.0f")
        profil["precaution_cible"] = c[2].number_input("Précaution visée (€)", min_value=0.0,
                                                       value=float(profil["precaution_cible"]), step=100.0,
                                                       format="%.0f")
        profil["precaution_actuelle"] = c[3].number_input("Précaution actuelle (€)", min_value=0.0,
                                                          value=float(profil["precaution_actuelle"]), step=50.0,
                                                          format="%.0f")

        st.subheader("Règles de trading")
        c = st.columns(4)
        trading["capital"] = c[0].number_input("Capital de trading (€)", min_value=0.0,
                                               value=float(trading["capital"]), step=50.0, format="%.0f")
        trading["risque_pct"] = c[1].number_input("Risque par trade (%)", min_value=0.1, max_value=5.0,
                                                  value=float(trading["risque_pct"]), step=0.1, format="%.1f")
        trading["frais_ordre"] = c[2].number_input("Frais par ordre (€)", min_value=0.0,
                                                   value=float(trading["frais_ordre"]), step=0.5)
        trading["enveloppe"] = c[3].selectbox("Enveloppe de trading", ["CTO", "PEA"],
                                              index=["CTO", "PEA"].index(trading["enveloppe"])
                                              if trading["enveloppe"] in ("CTO", "PEA") else 0)
        c = st.columns(4)
        trading["position_max_pct"] = c[0].number_input("Part max. par ligne (%)", min_value=5.0, max_value=100.0,
                                                        value=float(trading["position_max_pct"]), step=5.0,
                                                        format="%.0f")
        trading["multiple_atr_stop"] = c[1].number_input("Stop proposé (× ATR)", min_value=0.5, max_value=5.0,
                                                         value=float(trading["multiple_atr_stop"]), step=0.5,
                                                         format="%.1f")
        trading["objectif_r"] = c[2].number_input("Objectif proposé (× risque)", min_value=1.0, max_value=5.0,
                                                  value=float(trading["objectif_r"]), step=0.5, format="%.1f")
        trading["fractions"] = c[3].toggle("Fractions de titres", value=bool(trading["fractions"]))

        st.subheader("Fiscalité et fuseau horaire")
        c = st.columns(3)
        p["fiscalite"]["pfu_pct"] = c[0].number_input("Flat tax (%)", min_value=0.0, max_value=60.0,
                                                      value=float(p["fiscalite"]["pfu_pct"]), step=0.1, format="%.1f",
                                                      help="31,4 % depuis le 1er janvier 2026.")
        p["fiscalite"]["prelevements_sociaux_pct"] = c[1].number_input(
            "Prélèvements sociaux (%)", min_value=0.0, max_value=30.0,
            value=float(p["fiscalite"]["prelevements_sociaux_pct"]), step=0.1, format="%.1f", help="18,6 % depuis 2026.")
        fuseau = p.get("fuseau_horaire", "America/Cayenne")
        options = FUSEAUX if fuseau in FUSEAUX else [fuseau] + FUSEAUX
        p["fuseau_horaire"] = c[2].selectbox("Fuseau horaire", options, index=options.index(fuseau))

        st.subheader("Listes de suivi")
        st.caption("Symboles Yahoo Finance : cherche le titre sur finance.yahoo.com. Suffixes utiles : .PA (Paris), "
                   ".DE (Xetra), .AS (Amsterdam), .MI (Milan), .MC (Madrid). Indices : ^FCHI, ^GSPC…")
        marches = _liste("Vue Marchés", "liste_marches", p["listes"]["marches"])
        swing = _liste("Analyse swing", "liste_swing", p["listes"]["swing"])
        envoye = st.form_submit_button("Enregistrer", type="primary", icon=":material/save:")

    if envoye:
        p["listes"]["marches"] = config.normaliser_liste(marches.to_dict("records"))
        p["listes"]["swing"] = config.normaliser_liste(swing.to_dict("records"))
        commun.enregistrer_parametres(p)
        commun.vider_cache_cours()
        commun.flash("Paramètres enregistrés.")
        st.rerun()

    with st.expander("Revenir aux réglages d'origine"):
        confirme = st.checkbox("Je confirme : remplacer tous mes réglages par ceux d'origine")
        if st.button("Réinitialiser", disabled=not confirme, icon=":material/restart_alt:"):
            commun.enregistrer_parametres(copy.deepcopy(config.DEFAUTS))
            commun.vider_cache_cours()
            commun.flash("Réglages d'origine restaurés.")
            st.rerun()
    st.caption(f"Dossier de tes données : {config.dossier_donnees()}")
