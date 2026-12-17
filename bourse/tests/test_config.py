"""Paramètres : valeurs par défaut, fichier abîmé, sauvegarde, listes."""

from __future__ import annotations

import json

from noyau import config


def test_valeurs_par_defaut_sans_fichier(tmp_path):
    p = config.charger_parametres(tmp_path / "absent.json")
    assert p["trading"]["risque_pct"] == 1.0
    p["trading"]["risque_pct"] = 5
    assert config.DEFAUTS["trading"]["risque_pct"] == 1.0  # copie, pas une référence


def test_fichier_abime_jamais_ecrase(tmp_path):
    chemin = tmp_path / "parametres.json"
    chemin.write_text("{pas du json", encoding="utf-8")
    p = config.charger_parametres(chemin)
    assert "_avertissement" in p
    assert chemin.read_text(encoding="utf-8") == "{pas du json"


def test_aller_retour_et_listes_normalisees(tmp_path):
    chemin = tmp_path / "parametres.json"
    p = config.charger_parametres(chemin)
    p["profil"]["budget_mensuel"] = 180.0
    p["listes"]["swing"] = [{"ticker": " sap.de ", "nom": ""}, {"ticker": "SAP.DE", "nom": "Doublon"},
                            {"ticker": "nan"}, {"ticker": ""}]
    p["_avertissement"] = "ne doit pas être enregistré"
    config.sauvegarder_parametres(p, chemin)
    assert "_avertissement" not in json.loads(chemin.read_text(encoding="utf-8"))
    relu = config.charger_parametres(chemin)
    assert relu["profil"]["budget_mensuel"] == 180.0
    assert relu["listes"]["swing"] == [{"ticker": "SAP.DE", "nom": "SAP.DE", "categorie": "Autres"}]
    assert relu["trading"] == config.DEFAUTS["trading"]


def test_fusion_profonde():
    base = {"a": {"x": 1, "y": 2}, "l": [1, 2]}
    fusion = config.fusion_profonde(base, {"a": {"y": 3}, "l": [9]})
    assert fusion == {"a": {"x": 1, "y": 3}, "l": [9]}
    assert base["a"]["y"] == 2


def test_dossier_de_donnees_configurable(tmp_path, monkeypatch):
    monkeypatch.setenv("BOURSE_DONNEES", str(tmp_path))
    assert config.fichier_parametres() == tmp_path / "parametres.json"
