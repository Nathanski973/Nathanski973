"""Indicateurs techniques, signaux et climat de marché."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from noyau import donnees, indicateurs as ind


def _serie(valeurs, debut="2026-01-01", freq="B"):
    return pd.Series(valeurs, index=pd.date_range(debut, periods=len(valeurs), freq=freq), dtype=float)


def _ohlcv(cloture: pd.Series, ecart: float = 1.0, volume: float = 1000.0) -> pd.DataFrame:
    return pd.DataFrame({"Open": cloture, "High": cloture + ecart, "Low": cloture - ecart, "Close": cloture,
                         "Volume": volume}, index=cloture.index)


def test_moyenne_mobile_simple():
    mm = ind.sma(_serie([1, 2, 3, 4, 5]), 3)
    assert mm.isna().sum() == 2
    assert mm.iloc[-1] == pytest.approx(4.0)


def test_rsi_extremes():
    assert ind.rsi(_serie(range(1, 40))).iloc[-1] == pytest.approx(100.0)
    assert ind.rsi(_serie(range(40, 1, -1))).iloc[-1] == pytest.approx(0.0)
    assert ind.rsi(_serie([10.0] * 30)).iloc[-1] == pytest.approx(50.0)


def test_rsi_equilibre_vaut_50():
    # Hausses et baisses de même taille, en alternance : ni surachat ni survente.
    valeurs = [100 + (i % 2) for i in range(200)]
    assert ind.rsi(_serie(valeurs)).iloc[-1] == pytest.approx(50.0, abs=3)


def test_atr_amplitude_constante():
    cloture = _serie([50.0] * 40)
    df = _ohlcv(cloture, ecart=1.0)
    assert ind.atr(df["High"], df["Low"], df["Close"]).iloc[-1] == pytest.approx(2.0)


def test_bollinger_serie_plate():
    basse, milieu, haute = ind.bollinger(_serie([20.0] * 30))
    assert basse.iloc[-1] == milieu.iloc[-1] == haute.iloc[-1] == pytest.approx(20.0)


def test_variations_calendaires():
    s = _serie(np.linspace(100, 110, 400), debut="2025-06-02")
    assert ind.variation_jour(s) == pytest.approx((s.iloc[-1] / s.iloc[-2] - 1) * 100)
    fin_annee = s[s.index.year == s.index[-1].year - 1].iloc[-1]
    assert ind.variation_annee(s) == pytest.approx((s.iloc[-1] / fin_annee - 1) * 100)
    assert math.isnan(ind.variation_depuis(s, pd.DateOffset(years=5)))
    assert ind.variation_depuis(s, pd.DateOffset(months=1)) > 0


def test_base_100_commence_a_100():
    a = _serie([10, 11, 12])
    b = _serie([200, 190, 210])
    df = ind.base_100({"a": a, "b": b}, a.index[0])
    assert df.iloc[0].tolist() == [100.0, 100.0]
    assert df["b"].iloc[-1] == pytest.approx(105.0)


@pytest.mark.parametrize(("cours", "mm50", "mm200", "attendu"), [
    (110, 105, 100, "Haussière"),
    (90, 95, 100, "Baissière"),
    (105, 95, 100, "Mixte"),
    (float("nan"), 95, 100, "Indéterminée"),
])
def test_classer_tendance(cours, mm50, mm200, attendu):
    assert ind.classer_tendance(cours, mm50, mm200) == attendu


def test_analyser_cassure_en_tendance_haussiere():
    # Lente hausse, consolidation, puis clôture au-dessus du plus haut 20 jours avec du volume.
    valeurs = list(np.linspace(50, 100, 260)) + [100.0] * 25 + [104.0]
    df = _ohlcv(_serie(valeurs), ecart=0.5)
    df.loc[df.index[-1], "Volume"] = 3000.0
    a = ind.analyser(df)
    codes = {s.code for s in a["signaux"]}
    assert a["tendance"] == "Haussière"
    assert "cassure_20j" in codes
    assert a["ratio_volume"] == pytest.approx(3.0)


def test_analyser_repli_en_tendance_haussiere():
    valeurs = list(np.linspace(50, 100, 260)) + list(np.linspace(100, 93, 8))
    a = ind.analyser(_ohlcv(_serie(valeurs), ecart=0.5))
    codes = {s.code for s in a["signaux"]}
    assert a["tendance"] == "Haussière"
    assert "repli" in codes


def test_analyser_tendance_baissiere():
    # Baisse régulière de 0,19 par séance, amplitude de 0,1 : chaque clôture passe sous les plus bas récents.
    a = ind.analyser(_ohlcv(_serie(np.linspace(100, 50, 260)), ecart=0.05))
    codes = {s.code for s in a["signaux"]}
    assert a["tendance"] == "Baissière"
    assert "tendance_baissiere" in codes
    assert "plus_bas_20j" in codes


def test_analyser_sur_donnees_demo():
    a = ind.analyser(donnees.generer_demo("MC.PA"))
    for cle in ("cours", "var_1j", "var_ytd", "mm200", "rsi", "atr_pct", "signaux", "tendance"):
        assert cle in a
    assert 0 <= a["rsi"] <= 100


def _analyse(au_dessus: bool) -> dict:
    return {"au_dessus_mm200": au_dessus, "ecart_mm200_pct": 5.0 if au_dessus else -5.0}


def test_climat_favorable_mitige_defavorable():
    refs = ["A", "B", "C"]
    tous_haut = {t: _analyse(True) for t in refs}
    assert ind.climat_marche(tous_haut, refs, {}, vix=15)["niveau"] == "Favorable"
    assert ind.climat_marche(tous_haut, refs, {}, vix=32)["niveau"] == "Défavorable"
    assert ind.climat_marche(tous_haut, refs, {}, vix=27)["niveau"] == "Mitigé"
    tous_bas = {t: _analyse(False) for t in refs}
    assert ind.climat_marche(tous_bas, refs, {}, vix=15)["niveau"] == "Défavorable"
    assert ind.climat_marche({}, refs, {})["niveau"] == "Indéterminé"


def test_climat_cite_les_indices_a_la_francaise():
    climat = ind.climat_marche({"^GSPC": _analyse(True)}, ["^GSPC"], {"^GSPC": "S&P 500"}, vix=float("nan"))
    assert climat["raisons"] == ["S&P 500 au-dessus de sa moyenne 200 jours (+5,0 %)"]


@pytest.mark.parametrize(("vix", "lecture"), [(12, "marché très calme"), (18, "marché calme"),
                                              (22, "nervosité modérée"), (28, "nervosité élevée"),
                                              (40, "stress sur les marchés")])
def test_lecture_vix(vix, lecture):
    assert ind.lecture_vix(vix) == lecture
