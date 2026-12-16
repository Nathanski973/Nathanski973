"""Paramètres de l'application : valeurs par défaut, chargement, sauvegarde.

Les réglages personnels (budget, capital, listes de suivi) sont enregistrés
dans data/parametres.json. Le dossier data/ est exclu de Git : rien de
personnel ne part sur GitHub, même si le dépôt est public.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

RACINE = Path(__file__).resolve().parent.parent


def dossier_donnees() -> Path:
    """Dossier des données personnelles (modifiable via BOURSE_DONNEES)."""
    return Path(os.environ.get("BOURSE_DONNEES", RACINE / "data"))


def fichier_parametres() -> Path:
    return dossier_donnees() / "parametres.json"


# --------------------------------------------------------------------------
# Listes de suivi par défaut (symboles Yahoo Finance)
#
# Ce sont des exemples pour observer le marché, pas des recommandations
# d'achat. Tout se modifie dans la page Paramètres.
# --------------------------------------------------------------------------

LISTE_MARCHES: list[dict[str, str]] = [
    {"ticker": "^FCHI", "nom": "CAC 40", "categorie": "Actions"},
    {"ticker": "^STOXX50E", "nom": "Euro Stoxx 50", "categorie": "Actions"},
    {"ticker": "^GDAXI", "nom": "DAX", "categorie": "Actions"},
    {"ticker": "^GSPC", "nom": "S&P 500", "categorie": "Actions"},
    {"ticker": "^NDX", "nom": "Nasdaq 100", "categorie": "Actions"},
    {"ticker": "IWDA.AS", "nom": "MSCI World (ETF IWDA, EUR)", "categorie": "Actions"},
    {"ticker": "^N225", "nom": "Nikkei 225", "categorie": "Actions"},
    {"ticker": "^BVSP", "nom": "Bovespa (Brésil)", "categorie": "Actions"},
    {"ticker": "^VIX", "nom": "VIX (peur sur le S&P 500)", "categorie": "Taux & volatilité"},
    {"ticker": "^TNX", "nom": "Taux US à 10 ans (%)", "categorie": "Taux & volatilité"},
    {"ticker": "EURUSD=X", "nom": "EUR / USD", "categorie": "Devises"},
    {"ticker": "EURGBP=X", "nom": "EUR / GBP", "categorie": "Devises"},
    {"ticker": "GC=F", "nom": "Or (USD / once)", "categorie": "Matières premières"},
    {"ticker": "BZ=F", "nom": "Pétrole Brent (USD / baril)", "categorie": "Matières premières"},
    {"ticker": "BTC-EUR", "nom": "Bitcoin (EUR)", "categorie": "Crypto"},
    {"ticker": "ETH-EUR", "nom": "Ethereum (EUR)", "categorie": "Crypto"},
]

LISTE_SWING: list[dict[str, str]] = [
    {"ticker": "DCAM.PA", "nom": "Amundi PEA Monde (MSCI World)", "categorie": "ETF PEA"},
    {"ticker": "WPEA.PA", "nom": "iShares MSCI World Swap PEA", "categorie": "ETF PEA"},
    {"ticker": "CW8.PA", "nom": "Amundi MSCI World Swap", "categorie": "ETF PEA"},
    {"ticker": "PSP5.PA", "nom": "Amundi PEA S&P 500", "categorie": "ETF PEA"},
    {"ticker": "MC.PA", "nom": "LVMH", "categorie": "Actions France"},
    {"ticker": "AI.PA", "nom": "Air Liquide", "categorie": "Actions France"},
    {"ticker": "TTE.PA", "nom": "TotalEnergies", "categorie": "Actions France"},
    {"ticker": "SU.PA", "nom": "Schneider Electric", "categorie": "Actions France"},
    {"ticker": "AIR.PA", "nom": "Airbus", "categorie": "Actions France"},
    {"ticker": "SAN.PA", "nom": "Sanofi", "categorie": "Actions France"},
    {"ticker": "BNP.PA", "nom": "BNP Paribas", "categorie": "Actions France"},
    {"ticker": "SAP.DE", "nom": "SAP", "categorie": "Actions Europe"},
    {"ticker": "ASML.AS", "nom": "ASML", "categorie": "Actions Europe"},
]

# Indices qui servent à juger le « climat de marché ».
INDICES_CLIMAT: list[str] = ["^GSPC", "IWDA.AS", "^STOXX50E", "^FCHI"]

DEFAUTS: dict[str, Any] = {
    "version": 1,
    "fuseau_horaire": "America/Cayenne",
    "profil": {
        # Somme que tu peux mettre de côté chaque mois, tous usages confondus.
        "budget_mensuel": 150.0,
        # Part du budget réservée au trading une fois l'épargne de précaution faite.
        "part_trading_pct": 15.0,
        # Épargne de précaution visée (≈ 3 mois de dépenses) et déjà constituée.
        "precaution_cible": 1500.0,
        "precaution_actuelle": 0.0,
    },
    "trading": {
        "capital": 500.0,  # euros alloués au swing trading
        "risque_pct": 1.0,  # part du capital risquée par trade
        "frais_ordre": 1.0,  # Trade Republic : 1 € par ordre
        "enveloppe": "CTO",  # "PEA" : frais plafonnés à 0,5 % de l'ordre
        "position_max_pct": 25.0,  # part maximale du capital sur une seule ligne
        "multiple_atr_stop": 2.0,  # stop proposé à N fois l'ATR sous l'entrée
        "objectif_r": 2.0,  # objectif proposé à N fois le risque
        "fractions": False,  # achat de fractions de titres
    },
    # Fiscalité française en vigueur depuis le 1er janvier 2026 (LFSS 2026) :
    # flat tax 31,4 % = 12,8 % d'impôt + 18,6 % de prélèvements sociaux.
    "fiscalite": {
        "pfu_pct": 31.4,
        "prelevements_sociaux_pct": 18.6,
    },
    "listes": {
        "marches": LISTE_MARCHES,
        "swing": LISTE_SWING,
    },
}


def fusion_profonde(base: dict[str, Any], ajout: dict[str, Any]) -> dict[str, Any]:
    """Fusionne `ajout` dans une copie de `base`. Les listes sont remplacées."""
    resultat = copy.deepcopy(base)
    for cle, valeur in ajout.items():
        if isinstance(valeur, dict) and isinstance(resultat.get(cle), dict):
            resultat[cle] = fusion_profonde(resultat[cle], valeur)
        else:
            resultat[cle] = copy.deepcopy(valeur)
    return resultat


def normaliser_liste(lignes: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Nettoie une liste de suivi : symboles en majuscules, sans doublon ni ligne vide."""
    propres: list[dict[str, str]] = []
    vus: set[str] = set()
    for ligne in lignes or []:
        ticker = str(ligne.get("ticker") or "").strip().upper()
        if not ticker or ticker in vus or ticker.lower() in {"nan", "none"}:
            continue
        vus.add(ticker)
        nom = str(ligne.get("nom") or "").strip()
        categorie = str(ligne.get("categorie") or "").strip()
        propres.append(
            {
                "ticker": ticker,
                "nom": nom if nom and nom.lower() != "nan" else ticker,
                "categorie": categorie if categorie and categorie.lower() != "nan" else "Autres",
            }
        )
    return propres


def charger_parametres(chemin: Path | None = None) -> dict[str, Any]:
    """Charge les paramètres en complétant avec les valeurs par défaut.

    Un fichier illisible n'est jamais écrasé en silence : les valeurs par
    défaut sont utilisées et la clé `_avertissement` explique pourquoi.
    """
    chemin = chemin or fichier_parametres()
    parametres = copy.deepcopy(DEFAUTS)
    if not chemin.exists():
        return parametres
    try:
        contenu = json.loads(chemin.read_text(encoding="utf-8"))
        if not isinstance(contenu, dict):
            raise ValueError("le fichier ne contient pas un objet JSON")
    except (OSError, ValueError) as exc:
        parametres["_avertissement"] = (
            f"Le fichier {chemin.name} est illisible ({exc}). Valeurs par défaut "
            "utilisées ; le fichier n'a pas été modifié."
        )
        return parametres
    parametres = fusion_profonde(parametres, contenu)
    for nom_liste in ("marches", "swing"):
        parametres["listes"][nom_liste] = normaliser_liste(parametres["listes"].get(nom_liste, []))
    return parametres


def ecrire_atomique(chemin: Path, texte: str) -> None:
    """Écrit un fichier sans risque de le laisser à moitié écrit."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    descripteur, temporaire = tempfile.mkstemp(dir=chemin.parent, prefix=f".{chemin.name}.", suffix=".tmp")
    try:
        with os.fdopen(descripteur, "w", encoding="utf-8", newline="") as flux:
            flux.write(texte)
        os.replace(temporaire, chemin)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise


def sauvegarder_parametres(parametres: dict[str, Any], chemin: Path | None = None) -> Path:
    chemin = chemin or fichier_parametres()
    propres = {cle: valeur for cle, valeur in parametres.items() if not cle.startswith("_")}
    ecrire_atomique(chemin, json.dumps(propres, ensure_ascii=False, indent=2) + "\n")
    return chemin
