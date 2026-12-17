"""Tableau de bord Bourse : point d'entrée de l'application Streamlit.

Lancement : double-clic sur LANCER.bat (Windows), ou
    streamlit run app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vues import analyse, commun, guide, journal, marches, parametres, plan, portefeuille, position  # noqa: E402

st.set_page_config(page_title="Bourse · tableau de bord", page_icon=":material/monitoring:", layout="wide")

pages = {
    "Suivre": [
        st.Page(marches.afficher, title="Marchés", icon=":material/public:", url_path="marches", default=True),
        st.Page(analyse.afficher, title="Analyse swing", icon=":material/candlestick_chart:", url_path="analyse"),
    ],
    "Décider": [
        st.Page(position.afficher, title="Calculateur de position", icon=":material/calculate:", url_path="position"),
        st.Page(plan.afficher, title="Plan d'investissement", icon=":material/savings:", url_path="plan"),
    ],
    "Mesurer": [
        st.Page(journal.afficher, title="Journal de trading", icon=":material/edit_note:", url_path="journal"),
        st.Page(portefeuille.afficher, title="Portefeuille", icon=":material/account_balance_wallet:",
                url_path="portefeuille"),
    ],
    "Apprendre": [
        st.Page(guide.afficher, title="Guide", icon=":material/school:", url_path="guide"),
        st.Page(parametres.afficher, title="Paramètres", icon=":material/settings:", url_path="parametres"),
    ],
}

page = st.navigation(pages)
commun.barre_laterale()
page.run()
