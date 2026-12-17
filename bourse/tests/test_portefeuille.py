"""Portefeuille : saisie, valorisation en euros et répartition."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from noyau import portefeuille as pf


def _lignes() -> pd.DataFrame:
    return pd.DataFrame([
        {"ticker": "dcam.pa", "nom": "Amundi PEA Monde", "enveloppe": "PEA", "categorie": "Cœur",
         "quantite": 100, "pru": 5.0, "devise": ""},
        {"ticker": "AAPL", "nom": "Apple", "enveloppe": "CTO", "categorie": "Satellite",
         "quantite": 2, "pru": 180.0, "devise": "usd"},
        {"ticker": "", "nom": "Livret A", "enveloppe": "Livret", "categorie": "Précaution",
         "quantite": 1, "pru": 800.0, "devise": "EUR"},
        {"ticker": "INCONNU.PA", "nom": "Sans cours", "enveloppe": "CTO", "categorie": "Satellite",
         "quantite": 3, "pru": 10.0, "devise": "EUR"},
        {"ticker": "", "nom": "", "enveloppe": "", "categorie": "", "quantite": None, "pru": None, "devise": ""},
    ])


def test_typage():
    d = pf.typer(_lignes())
    assert len(d) == 4  # la ligne vide est écartée
    assert d.loc[0, "ticker"] == "DCAM.PA"
    assert d.loc[0, "devise"] == "EUR"
    assert d.loc[1, "devise"] == "USD"


def test_valorisation():
    detail, resume = pf.valoriser(_lignes(), {"DCAM.PA": 5.5, "AAPL": 230.0}, eurusd=1.15)
    assert detail.loc[0, "valeur"] == pytest.approx(550)
    assert detail.loc[1, "valeur"] == pytest.approx(2 * 230 / 1.15)
    assert detail.loc[2, "statut"] == "Hors marché"
    assert detail.loc[2, "valeur"] == pytest.approx(800)
    assert detail.loc[3, "statut"] == "Cours indisponible"
    assert math.isnan(detail.loc[3, "valeur"])
    assert resume["lignes_sans_cours"] == 1
    assert resume["valeur_totale"] == pytest.approx(550 + 400 + 800)
    assert resume["par_categorie"]["Précaution"] == pytest.approx(800)
    assert detail["poids_pct"].sum() == pytest.approx(100)


def test_valorisation_sans_taux_de_change():
    detail, _ = pf.valoriser(_lignes(), {"DCAM.PA": 5.5, "AAPL": 230.0}, eurusd=None)
    assert detail.loc[1, "statut"] == "Taux EUR/USD indisponible"


def test_sauvegarde_et_relecture(tmp_path):
    chemin = pf.sauvegarder_portefeuille(_lignes(), tmp_path / "portefeuille.csv")
    pd.testing.assert_frame_equal(pf.charger_portefeuille(chemin), pf.typer(_lignes()))
