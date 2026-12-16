"""Chaque page s'affiche sans erreur, en mode démo, avec et sans données personnelles."""

from __future__ import annotations

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from noyau import journal as jr
from noyau import portefeuille as pf

PAGES = ["marches", "analyse", "position", "plan", "journal", "portefeuille", "guide", "parametres"]


def _page(nom: str) -> None:
    import importlib

    from vues import commun

    commun.barre_laterale()
    importlib.import_module(f"vues.{nom}").afficher()


@pytest.fixture(autouse=True)
def environnement(tmp_path, monkeypatch):
    monkeypatch.setenv("BOURSE_DEMO", "1")
    monkeypatch.setenv("BOURSE_DONNEES", str(tmp_path))
    return tmp_path


def _remplir(dossier) -> None:
    journal = jr.journal_vide()
    for i, (prix_sortie, compte) in enumerate([(66, "Papier"), (47.5, "Papier"), (58, "Réel"), (None, "Réel")]):
        journal = jr.ajouter_trade(journal, compte=compte, enveloppe="PEA", ticker="AI.PA", setup="Repli en tendance",
                                   date_entree=f"2026-10-{i + 1:02d}", prix_entree=55, quantite=10, stop_initial=50,
                                   objectif=65, frais_entree=1)
        if prix_sortie:
            journal = jr.cloturer_trade(journal, i + 1, date_sortie=f"2026-11-{i + 1:02d}", prix_sortie=prix_sortie,
                                        frais_sortie=1, motif="Autre", discipline=4)
    jr.sauvegarder_journal(journal, dossier / "journal.csv")
    portefeuille = pd.DataFrame([
        {"ticker": "DCAM.PA", "nom": "ETF Monde", "enveloppe": "PEA", "categorie": "Cœur", "quantite": 120,
         "pru": 5.1, "devise": "EUR"},
        {"ticker": "", "nom": "Livret A", "enveloppe": "Livret", "categorie": "Précaution", "quantite": 1,
         "pru": 900, "devise": "EUR"},
        {"ticker": "MC.PA", "nom": "LVMH", "enveloppe": "PEA", "categorie": "Satellite", "quantite": 1,
         "pru": 600, "devise": "EUR"},
        {"ticker": "INCONNU.XX", "nom": "Symbole faux", "enveloppe": "CTO", "categorie": "Satellite",
         "quantite": 2, "pru": 10, "devise": "EUR"},
    ])
    pf.sauvegarder_portefeuille(portefeuille, dossier / "portefeuille.csv")


@pytest.mark.parametrize("nom", PAGES)
def test_page_vide(nom):
    at = AppTest.from_function(_page, args=(nom,), default_timeout=120)
    at.run()
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.parametrize("nom", ["journal", "portefeuille"])
def test_page_avec_donnees(nom, environnement):
    _remplir(environnement)
    at = AppTest.from_function(_page, args=(nom,), default_timeout=120)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]


def test_calculateur_alerte_frais():
    """Avec 500 € et 1 % de risque, le calculateur doit signaler le poids des frais."""
    at = AppTest.from_function(_page, args=("position",), default_timeout=120)
    at.run()
    assert not at.exception
    alertes = " ".join(w.value for w in at.warning)
    assert "frais représentent" in alertes


def test_journal_ajout_par_formulaire(environnement):
    at = AppTest.from_function(_page, args=("journal",), default_timeout=120)
    at.run()
    at.text_input[0].input("tte.pa")
    champs = {n.label: n for n in at.number_input}
    champs["Prix d'entrée (€)"].set_value(56.0)
    champs["Quantité"].set_value(4.0)
    champs["Stop initial (€)"].set_value(53.0)
    at.button(key="FormSubmitter:nouveau_trade-Enregistrer le trade").click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    journal = jr.charger_journal(environnement / "journal.csv")
    assert list(journal["ticker"]) == ["TTE.PA"]


def test_guide_se_lit_chapitre_par_chapitre():
    at = AppTest.from_function(_page, args=("guide",)).run()
    assert not at.exception
    assert not at.error
    chapitres = at.selectbox(key="chapitre_guide")
    assert len(chapitres.options) >= 10
    assert chapitres.value == chapitres.options[0]
    suivant = next(b for b in at.button if b.label == "Suivant")
    suivant.click().run()
    assert at.selectbox(key="chapitre_guide").value == chapitres.options[1]
    assert not at.exception
