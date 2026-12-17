"""Lecture des téléchargements Yahoo Finance et données de démonstration."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from noyau import donnees

PRIX = ["Open", "High", "Low", "Close", "Volume"]


def _brut(tickers, ordre="ticker", tz=None):
    index = pd.date_range("2026-12-01", periods=5, freq="B", tz=tz)
    colonnes = pd.MultiIndex.from_product([tickers, PRIX], names=["Ticker", "Price"])
    if ordre == "prix":
        colonnes = pd.MultiIndex.from_product([PRIX, tickers], names=["Price", "Ticker"])
    valeurs = np.arange(len(index) * len(colonnes), dtype=float).reshape(len(index), len(colonnes)) + 1
    return pd.DataFrame(valeurs, index=index, columns=colonnes)


@pytest.mark.parametrize("ordre", ["ticker", "prix"])
def test_multiindex_dans_les_deux_sens(ordre):
    resultat = donnees.normaliser_telechargement(_brut(["AI.PA", "MC.PA"], ordre), ["mc.pa", "ai.pa"])
    assert sorted(resultat) == ["AI.PA", "MC.PA"]
    for df in resultat.values():
        assert list(df.columns) == PRIX
        assert df.index.name == "Date"
        assert len(df) == 5


def test_symbole_absent_ou_sans_donnees():
    brut = _brut(["AI.PA", "XX.PA"])
    brut.loc[:, ("XX.PA", slice(None))] = np.nan
    resultat = donnees.normaliser_telechargement(brut, ["AI.PA", "XX.PA", "ZZ.PA"])
    assert list(resultat) == ["AI.PA"]


def test_un_seul_niveau_et_fuseau_retire():
    brut = _brut(["AI.PA"], tz="Europe/Paris").droplevel(0, axis=1)
    resultat = donnees.normaliser_telechargement(brut, ["AI.PA"])
    assert resultat["AI.PA"].index.tz is None


def test_adj_close_de_secours():
    index = pd.date_range("2026-12-01", periods=3, freq="B")
    brut = pd.DataFrame({"Adj Close": [1.0, 2.0, 3.0]}, index=index)
    df = donnees.normaliser_telechargement(brut, ["AI.PA"])["AI.PA"]
    assert df["Close"].tolist() == [1.0, 2.0, 3.0]
    assert df["High"].tolist() == [1.0, 2.0, 3.0]


def test_rien_a_lire():
    assert donnees.normaliser_telechargement(None, ["AI.PA"]) == {}
    assert donnees.normaliser_telechargement(pd.DataFrame(), ["AI.PA"]) == {}


def test_symboles_nettoyes():
    assert donnees.symboles([" ai.pa", "AI.PA", "", "mc.pa"]) == ["AI.PA", "MC.PA"]


def test_demo_reproductible_et_coherente():
    fin = pd.Timestamp("2026-12-16")
    a = donnees.generer_demo("MC.PA", fin=fin)
    b = donnees.generer_demo("mc.pa", fin=fin)
    pd.testing.assert_frame_equal(a, b)
    assert a["Close"].iloc[-1] == pytest.approx(donnees.NIVEAUX_DEMO["MC.PA"])
    assert (a["High"] >= a[["Open", "Close"]].max(axis=1)).all()
    assert (a["Low"] <= a[["Open", "Close"]].min(axis=1)).all()
    assert a.index.day_of_week.max() <= 4  # jours ouvrés


def test_demo_crypto_tous_les_jours_et_volatilite_raisonnable():
    btc = donnees.generer_demo("BTC-EUR", fin=pd.Timestamp("2026-12-16"))
    assert btc.index.day_of_week.max() == 6
    eurusd = donnees.generer_demo("EURUSD=X", fin=pd.Timestamp("2026-12-16"))["Close"]
    assert np.log(eurusd / eurusd.shift(1)).abs().max() < 0.02


def test_recuperer_en_mode_demo():
    series, manquants = donnees.recuperer(["^FCHI", "inconnu"], demo=True)
    assert set(series) == {"^FCHI", "INCONNU"}
    assert manquants == []


def _faux_yahoo(monkeypatch, *reponses):
    """Remplace Yahoo par une suite de réponses (symboles renvoyés) et note les demandes reçues."""
    demandes, suite = [], iter(reponses)

    def telecharger(tickers, periode="2y"):
        demandes.append(list(tickers))
        recus = next(suite)
        if not recus:  # comme le vrai téléchargement quand rien ne revient
            raise donnees.ErreurDonnees("aucune donnée")
        return {t: donnees.generer_demo(t) for t in recus}

    monkeypatch.setattr(donnees, "telecharger_yahoo", telecharger)
    monkeypatch.setattr(donnees, "PAUSE_RELANCE", 0)
    return demandes


def test_relance_recupere_un_symbole_oublie(monkeypatch):
    demandes = _faux_yahoo(monkeypatch, ["^FCHI"], ["^GSPC"])
    series, manquants = donnees.recuperer(["^FCHI", "^GSPC"])
    assert set(series) == {"^FCHI", "^GSPC"}
    assert manquants == []
    assert demandes == [["^FCHI", "^GSPC"], ["^GSPC"]]  # seul le manquant est redemandé


def test_relance_ratee_garde_les_cours_deja_recus(monkeypatch):
    demandes = _faux_yahoo(monkeypatch, ["^FCHI"], [])
    series, manquants = donnees.recuperer(["^FCHI", "FAUX"])
    assert set(series) == {"^FCHI"}
    assert manquants == ["FAUX"]
    assert len(demandes) == 2  # une seule relance


def test_pas_de_relance_si_tout_est_recu(monkeypatch):
    demandes = _faux_yahoo(monkeypatch, ["^FCHI", "^GSPC"])
    assert donnees.recuperer(["^FCHI", "^GSPC"])[1] == []
    assert len(demandes) == 1


def test_panne_totale_toujours_signalee(monkeypatch):
    demandes = _faux_yahoo(monkeypatch, [])
    with pytest.raises(donnees.ErreurDonnees):
        donnees.recuperer(["^FCHI"])
    assert len(demandes) == 1
