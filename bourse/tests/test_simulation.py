"""Projections d'épargne, fiscalité de sortie et simulations."""

from __future__ import annotations

import pytest

from noyau import simulation as sim


def test_dca_sans_rendement_rend_les_versements():
    df = sim.projeter_dca(150, 20, rendement_pct=0, frais_pct=0)
    assert df["valeur"].iloc[-1] == pytest.approx(36_000)
    assert df["verse"].iloc[-1] == pytest.approx(36_000)
    assert len(df) == 20 * 12 + 1


def test_dca_reference_du_guide():
    # 150 € par mois, 20 ans, 6 % par an, 0,2 % de frais : environ 66 700 € (chiffre cité dans le guide).
    valeur = sim.projeter_dca(150, 20, rendement_pct=6, frais_pct=0.2)["valeur"].iloc[-1]
    assert valeur == pytest.approx(66_736, abs=5)


def test_inflation_reduit_la_valeur_reelle():
    df = sim.projeter_dca(100, 10, rendement_pct=5, frais_pct=0, inflation_pct=2)
    assert df["valeur_reelle"].iloc[-1] < df["valeur"].iloc[-1]


@pytest.mark.parametrize(("enveloppe", "annees", "taux"), [
    ("PEA", 6, 18.6), ("PEA", 3, 31.4), ("CTO", 10, 31.4), ("Livret", 10, 0.0),
])
def test_impot_plus_value(enveloppe, annees, taux):
    assert sim.impot_plus_value(15_000, 10_000, enveloppe, annees) == pytest.approx(5_000 * taux / 100)


def test_pas_d_impot_sans_gain():
    assert sim.impot_plus_value(9_000, 10_000, "CTO", 3) == 0.0


def test_monte_carlo_reproductible_et_ordonne():
    a = sim.monte_carlo_dca(150, 20, 6, 15)
    b = sim.monte_carlo_dca(150, 20, 6, 15)
    assert a["mediane"] == b["mediane"]
    assert a["verse_total"] == pytest.approx(36_000)
    fin = a["tableau"].iloc[-1]
    assert fin["p5"] <= fin["p25"] <= fin["p50"] <= fin["p75"] <= fin["p90"]
    assert 0 < a["proba_perte"] < 0.5


def test_commencer_tot_rapporte_plus():
    df = sim.effet_du_temps(150, [20, 25, 30], age_fin=60, rendement_pct=6)
    assert df["valeur"].is_monotonic_decreasing
    # Cinq ans d'avance : 9 000 € de versements en plus, environ 75 000 € de plus à l'arrivée (guide).
    assert df["verse"].iloc[0] - df["verse"].iloc[1] == pytest.approx(9_000)
    assert df["valeur"].iloc[0] - df["valeur"].iloc[1] == pytest.approx(74_000, rel=0.03)


def test_les_frais_coutent_de_plus_en_plus():
    df = sim.impact_frais(150, 20, 6)
    assert df["manque_a_gagner"].iloc[0] == 0
    assert df["manque_a_gagner"].is_monotonic_increasing


def test_repartition_phase_precaution():
    r = sim.repartition_mensuelle(150, precaution_cible=1500, precaution_actuelle=0, part_trading_pct=15)
    assert r["phase"] == 1
    assert r["livret"] == pytest.approx(90)
    assert r["etf"] == pytest.approx(60)
    assert r["trading"] == 0
    assert r["mois_restants"] == 17


def test_repartition_phase_investissement_plafonne_le_trading():
    r = sim.repartition_mensuelle(200, precaution_cible=1500, precaution_actuelle=1500, part_trading_pct=50)
    assert r["phase"] == 2
    assert r["part_trading_retenue"] == 20
    assert r["trading"] == pytest.approx(40)
    assert r["etf"] == pytest.approx(160)


def test_simulation_de_trades():
    r = sim.simuler_trades(500, 1, taux_reussite_pct=45, ratio_gain_risque=2, frais_par_trade=2)
    assert r["frais_r"] == pytest.approx(0.4)
    assert r["courbes"].shape == (300, 101)
    parfait = sim.simuler_trades(500, 1, taux_reussite_pct=100, ratio_gain_risque=2, frais_par_trade=0)
    assert parfait["proba_perte"] == 0
