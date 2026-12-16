"""Taille de position, frais (dont le plafond du PEA) et espérance."""

from __future__ import annotations

import pytest

from noyau import risque


def test_frais_cto_et_plafond_pea():
    cto = risque.modele_frais("CTO", 1.0)
    pea = risque.modele_frais("pea", 1.0)
    assert cto.pour(100) == 1.0
    assert pea.pour(100) == pytest.approx(0.5)  # 0,5 % de 100 €
    assert pea.pour(1000) == 1.0
    assert cto.pour(0) == 0.0


def test_position_petit_compte_cto():
    r = risque.calculer_position(500, 1, entree=50, stop=47.5, objectif=55, frais=risque.modele_frais("CTO", 1))
    assert r.quantite == 1
    assert r.perte_max == pytest.approx(4.5)
    assert r.part_frais_pct == pytest.approx(44.44, abs=0.01)
    assert r.rr_brut == pytest.approx(2.0)
    assert r.rr_net == pytest.approx(3 / 4.5)
    assert r.limite_par == "risque"
    assert len(r.alertes) == 2


def test_position_pea_plus_grand_compte():
    r = risque.calculer_position(2000, 1, entree=50, stop=47.5, objectif=55, frais=risque.modele_frais("PEA", 1))
    assert r.quantite == 7
    assert r.perte_max == pytest.approx(19.5)
    assert r.perte_max <= r.risque_autorise
    assert r.rr_net == pytest.approx(33 / 19.5)


def test_position_limitee_par_le_capital():
    r = risque.calculer_position(1000, 5, entree=100, stop=99, frais=risque.ModeleFrais(1.0))
    assert r.limite_par == "capital"
    assert r.quantite == 9
    assert r.montant_investi + r.frais_entree <= 1000


def test_position_plafonnee_par_ligne():
    r = risque.calculer_position(1000, 5, entree=100, stop=99, frais=risque.ModeleFrais(1.0), position_max_pct=25)
    assert r.limite_par == "ligne"
    assert r.quantite == 2


def test_frais_superieurs_au_risque():
    r = risque.calculer_position(100, 1, entree=20, stop=19, frais=risque.ModeleFrais(1.0))
    assert r.quantite == 0
    assert "dépassent" in r.alertes[0]


def test_fractions_respectent_le_risque():
    r = risque.calculer_position(500, 1, entree=50, stop=47.5, frais=risque.ModeleFrais(0.0), fractions=True)
    assert r.quantite == pytest.approx(2.0)
    r = risque.calculer_position(500, 1, entree=51, stop=47.5, frais=risque.ModeleFrais(0.0), fractions=True)
    assert r.quantite != int(r.quantite)
    assert r.perte_max <= 5.0 + 1e-9


def test_stop_trop_serre_par_rapport_a_l_atr():
    r = risque.calculer_position(5000, 1, entree=50, stop=49.5, frais=risque.ModeleFrais(1.0), atr=1.2)
    assert any("ATR" in a for a in r.alertes)


@pytest.mark.parametrize("arguments", [
    {"capital": 0, "risque_pct": 1, "entree": 50, "stop": 45},
    {"capital": 500, "risque_pct": 0, "entree": 50, "stop": 45},
    {"capital": 500, "risque_pct": 1, "entree": 50, "stop": 50},
    {"capital": 500, "risque_pct": 1, "entree": 50, "stop": 45, "objectif": 49},
])
def test_entrees_invalides(arguments):
    with pytest.raises(ValueError):
        risque.calculer_position(**arguments)


def test_stop_et_objectif_derives():
    assert risque.stop_atr(50, 1.5, 2) == pytest.approx(47.0)
    assert risque.objectif_r(50, 47, 2) == pytest.approx(56.0)


def test_esperance_et_taux_minimal():
    assert risque.esperance_r(45, 2) == pytest.approx(0.35)
    assert risque.esperance_r(45, 2, frais_r=0.4) == pytest.approx(-0.05)
    assert risque.taux_reussite_minimal(2) == pytest.approx(100 / 3)
    assert risque.taux_reussite_minimal(2, 0.4) == pytest.approx(46.667, abs=0.001)
