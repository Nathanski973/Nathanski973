"""Journal de trading : saisie, validation, statistiques et verdict."""

from __future__ import annotations

import pandas as pd
import pytest

from noyau import journal as jr


def _trade(d, prix_sortie=None, **options):
    valeurs = {"compte": "Papier", "enveloppe": "CTO", "ticker": "tte.pa", "date_entree": "2026-10-01",
               "prix_entree": 56.0, "quantite": 4, "stop_initial": 53.0, "objectif": 62.0, "frais_entree": 1.0}
    valeurs.update(options)
    d = jr.ajouter_trade(d, **valeurs)
    if prix_sortie is not None:
        d = jr.cloturer_trade(d, int(d["id"].max()), date_sortie="2026-10-10", prix_sortie=prix_sortie,
                              frais_sortie=1.0, motif="Autre", discipline=4)
    return d


def test_ajout_cloture_et_multiple_de_r():
    d = _trade(jr.journal_vide(), prix_sortie=62.0)
    e = jr.enrichir(d).iloc[0]
    assert e["ticker"] == "TTE.PA"
    assert e["statut"] == "Clôturé"
    assert e["pnl_net"] == pytest.approx(4 * 6 - 2)
    assert e["risque_initial"] == pytest.approx(12)
    assert e["r_multiple"] == pytest.approx(22 / 12)
    assert e["duree_jours"] == 9


def test_identifiants_successifs():
    d = _trade(_trade(_trade(jr.journal_vide())))
    assert d["id"].tolist() == [1, 2, 3]


@pytest.mark.parametrize("options", [
    {"ticker": " "},
    {"stop_initial": 56.0},
    {"objectif": 50.0},
    {"quantite": 0},
])
def test_validation_a_la_saisie(options):
    with pytest.raises(ValueError):
        _trade(jr.journal_vide(), **options)


def test_cloture_invalide():
    d = _trade(jr.journal_vide(), prix_sortie=60.0)
    with pytest.raises(ValueError, match="déjà clôturé"):
        jr.cloturer_trade(d, 1, date_sortie="2026-10-12", prix_sortie=61.0)
    d = _trade(jr.journal_vide())
    with pytest.raises(ValueError, match="précède"):
        jr.cloturer_trade(d, 1, date_sortie="2026-09-01", prix_sortie=61.0)
    with pytest.raises(ValueError, match="introuvable"):
        jr.cloturer_trade(d, 99, date_sortie="2026-10-12", prix_sortie=61.0)


def test_sauvegarde_et_relecture(tmp_path):
    d = _trade(_trade(jr.journal_vide(), prix_sortie=60.0), setup="Cassure 20 jours", commentaire="Plan suivi, ok")
    chemin = jr.sauvegarder_journal(d, tmp_path / "journal.csv")
    relu = jr.charger_journal(chemin)
    pd.testing.assert_frame_equal(relu, jr.typer(d))
    assert relu.loc[1, "commentaire"] == "Plan suivi, ok"


def test_journal_absent_donne_un_journal_vide(tmp_path):
    assert jr.charger_journal(tmp_path / "absent.csv").empty


def test_export_excel_francais():
    octets = jr.export_excel(_trade(jr.journal_vide(), prix_sortie=60.5))
    assert octets.startswith(b"\xef\xbb\xbf")
    texte = octets.decode("utf-8-sig")
    assert texte.splitlines()[0].startswith("id;compte;")
    assert "60,5" in texte


def test_statistiques():
    d = jr.journal_vide()
    for sortie in (59.0, 53.0, 62.0):  # +10, -14, +22 nets
        d = _trade(d, prix_sortie=sortie)
    s = jr.statistiques(d)
    assert s["n_trades"] == 3
    assert s["taux_reussite"] == pytest.approx(200 / 3)
    assert s["resultat_net"] == pytest.approx(18)
    assert s["facteur_profit"] == pytest.approx(32 / 14)
    assert s["frais_totaux"] == pytest.approx(6)
    assert s["pire_serie"] == 1
    assert s["discipline_moyenne"] == pytest.approx(4)


def test_statistiques_par_compte():
    d = _trade(_trade(jr.journal_vide(), prix_sortie=59.0), prix_sortie=53.0, compte="Réel")
    assert jr.statistiques(d, "Papier")["n_trades"] == 1
    assert jr.statistiques(d, "Réel")["resultat_net"] == pytest.approx(-14)


def test_verdicts():
    assert jr.verdict({"n_trades": 0})[0] == "info"
    assert jr.verdict({"n_trades": 5})[0] == "info"
    assert jr.verdict({"n_trades": 25, "esperance": -1.0, "facteur_profit": 0.8})[0] == "erreur"
    assert jr.verdict({"n_trades": 25, "esperance": 0.5, "facteur_profit": 1.1})[0] == "avertissement"
    assert jr.verdict({"n_trades": 25, "esperance": 3.0, "facteur_profit": 1.8})[0] == "succes"
