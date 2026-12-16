"""Rapports Markdown utilisés par les compétences Claude."""

from __future__ import annotations

import pytest

import rapport
from noyau import config
from noyau import journal as jr


@pytest.fixture(autouse=True)
def donnees_temporaires(tmp_path, monkeypatch):
    monkeypatch.setenv("BOURSE_DONNEES", str(tmp_path))
    return tmp_path


def test_point_de_marche_demo():
    texte = rapport.rapport_marche(config.charger_parametres(), demo=True)
    assert "## Climat : " in texte
    assert "données simulées" in texte
    assert "| Marché | Cours |" in texte
    assert "## Liste de suivi swing" in texte
    assert "Euronext Paris" in texte


def test_revue_journal_vide():
    texte = rapport.rapport_journal(config.charger_parametres())
    assert "Aucun trade clôturé" in texte


def test_revue_journal_signale_les_ecarts_aux_regles():
    d = jr.journal_vide()
    # Trade 1 : conforme (risque 3 € + 2 € de frais = 5 €, gain visé 2 R).
    d = jr.ajouter_trade(d, compte="Papier", enveloppe="CTO", ticker="TTE.PA", date_entree="2026-10-01",
                         prix_entree=56, quantite=1, stop_initial=53, objectif=62, frais_entree=1,
                         setup="Repli en tendance")
    d = jr.cloturer_trade(d, 1, date_sortie="2026-10-08", prix_sortie=62, frais_sortie=1, discipline=5)
    # Trade 2 : trop risqué, gain visé insuffisant, sorti bien sous le stop, discipline faible.
    d = jr.ajouter_trade(d, compte="Papier", enveloppe="CTO", ticker="MC.PA", date_entree="2026-10-10",
                         prix_entree=600, quantite=1, stop_initial=585, objectif=620, frais_entree=1)
    d = jr.cloturer_trade(d, 2, date_sortie="2026-10-20", prix_sortie=570, frais_sortie=1, discipline=2)
    jr.sauvegarder_journal(d)

    texte = rapport.rapport_journal(config.charger_parametres())
    lignes = {ligne.split(" | ")[0].lstrip("| "): ligne for ligne in texte.splitlines() if ligne.startswith("| ")}
    assert lignes["Risque au stop > risque maximal (frais estimés compris)"].endswith("| n° 2 |")
    assert lignes["Gain visé < 2 fois le risque (avant frais)"].endswith("| n° 2 |")
    assert lignes["Perte hors frais au-delà de −1,25 R (stop déplacé ou gap ?)"].endswith("| n° 2 |")
    assert lignes["Discipline notée 3 ou moins"].endswith("| n° 2 |")
    assert "## Compte Papier" in texte
    assert "### Par configuration" in texte


def test_ligne_de_commande(capsys):
    assert rapport.main(["marche", "--demo"]) == 0
    assert "# Point de marché du" in capsys.readouterr().out
