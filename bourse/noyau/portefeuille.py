"""Portefeuille : positions détenues, valorisation et répartition cœur / satellite.

Le prix de revient unitaire (PRU) se saisit en euros, tel que l'affiche
Trade Republic. Pour un livret, laisse le symbole vide : quantité 1 et PRU
égal au solde.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pandas as pd

from noyau.config import dossier_donnees, ecrire_atomique

COLONNES = ["ticker", "nom", "enveloppe", "categorie", "quantite", "pru", "devise"]
ENVELOPPES = ["PEA", "CTO", "Livret", "Autre"]
CATEGORIES = ["Cœur", "Satellite", "Précaution"]
DEVISES = ["EUR", "USD"]


def fichier_portefeuille() -> Path:
    return dossier_donnees() / "portefeuille.csv"


def typer(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    for colonne in COLONNES:
        if colonne not in d.columns:
            d[colonne] = None
    d = d[COLONNES].reset_index(drop=True)
    for colonne in ("quantite", "pru"):
        d[colonne] = pd.to_numeric(d[colonne], errors="coerce").astype(float)
    for colonne in ("ticker", "nom", "enveloppe", "categorie", "devise"):
        d[colonne] = d[colonne].where(d[colonne].notna(), "").astype(str).str.strip()
    d["ticker"] = d["ticker"].str.upper()
    d["devise"] = d["devise"].str.upper().where(d["devise"] != "", "EUR")
    # Une ligne sans symbole ni nom ni quantité est une ligne vide : on l'écarte.
    vide = (d["ticker"] == "") & (d["nom"] == "") & d["quantite"].isna()
    return d[~vide].reset_index(drop=True)


def portefeuille_vide() -> pd.DataFrame:
    return typer(pd.DataFrame(columns=COLONNES))


def charger_portefeuille(chemin: Path | None = None) -> pd.DataFrame:
    chemin = chemin or fichier_portefeuille()
    if not chemin.exists():
        return portefeuille_vide()
    return typer(pd.read_csv(chemin, dtype=str, keep_default_na=False))


def sauvegarder_portefeuille(df: pd.DataFrame, chemin: Path | None = None) -> Path:
    chemin = chemin or fichier_portefeuille()
    ecrire_atomique(chemin, typer(df).to_csv(index=False))
    return chemin


def valoriser(df: pd.DataFrame, cours: dict[str, float], eurusd: float | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Valeur actuelle de chaque ligne en euros, plus-values et répartition."""
    d = typer(df)
    lignes = []
    for _, ligne in d.iterrows():
        quantite = ligne["quantite"] if not math.isnan(ligne["quantite"]) else 0.0
        pru = ligne["pru"] if not math.isnan(ligne["pru"]) else 0.0
        investi = quantite * pru
        statut = "OK"
        if not ligne["ticker"]:
            dernier, valeur, statut = math.nan, investi, "Hors marché"
        else:
            dernier = cours.get(ligne["ticker"], math.nan)
            if math.isnan(dernier):
                valeur, statut = math.nan, "Cours indisponible"
            elif ligne["devise"] == "USD":
                if eurusd and eurusd > 0:
                    valeur = quantite * dernier / eurusd
                else:
                    valeur, statut = math.nan, "Taux EUR/USD indisponible"
            else:
                valeur = quantite * dernier
        plus_value = valeur - investi if not math.isnan(valeur) else math.nan
        lignes.append({
            **ligne.to_dict(), "cours": dernier, "valeur": valeur, "investi": investi,
            "plus_value": plus_value,
            "plus_value_pct": plus_value / investi * 100 if investi and not math.isnan(plus_value) else math.nan,
            "statut": statut,
        })
    detail = pd.DataFrame(lignes, columns=COLONNES + ["cours", "valeur", "investi", "plus_value",
                                                      "plus_value_pct", "statut"])
    valeurs = detail["valeur"].fillna(0)
    total = float(valeurs.sum())
    detail["poids_pct"] = valeurs / total * 100 if total > 0 else math.nan
    connus = detail[detail["valeur"].notna()]
    resume = {
        "valeur_totale": total,
        "investi_total": float(connus["investi"].sum()),
        "plus_value_totale": float(connus["plus_value"].sum()),
        "lignes_sans_cours": int((detail["statut"] != "OK").sum() - (detail["statut"] == "Hors marché").sum()),
        "par_categorie": connus.groupby("categorie")["valeur"].sum().to_dict() if not connus.empty else {},
        "par_enveloppe": connus.groupby("enveloppe")["valeur"].sum().to_dict() if not connus.empty else {},
    }
    return detail, resume
