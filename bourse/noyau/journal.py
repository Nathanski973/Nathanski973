"""Journal de trading : chaque trade noté, et des statistiques sans complaisance.

Le journal est le seul juge honnête d'une méthode de trading. Les chiffres
qui comptent : l'espérance par trade (frais compris), le facteur de profit,
la pire série de pertes. En dessous de 20 à 30 trades, on ne conclut rien.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from noyau import format as fmt
from noyau.config import dossier_donnees, ecrire_atomique

COLONNES = [
    "id", "compte", "enveloppe", "ticker", "nom", "setup", "date_entree", "prix_entree", "quantite",
    "stop_initial", "objectif", "frais_entree", "date_sortie", "prix_sortie", "frais_sortie",
    "motif_sortie", "discipline", "commentaire",
]
NUMERIQUES = ["prix_entree", "quantite", "stop_initial", "objectif", "frais_entree", "prix_sortie",
              "frais_sortie", "discipline"]
DATES = ["date_entree", "date_sortie"]
TEXTES = ["compte", "enveloppe", "ticker", "nom", "setup", "motif_sortie", "commentaire"]

COMPTES = ["Papier", "Réel"]
ENVELOPPES = ["CTO", "PEA"]
SETUPS = ["Repli en tendance", "Cassure 20 jours", "Autre"]
MOTIFS = ["Objectif atteint", "Stop touché", "Stop suiveur", "Sortie manuelle", "Autre"]


def fichier_journal() -> Path:
    return dossier_donnees() / "journal.csv"


def typer(df: pd.DataFrame) -> pd.DataFrame:
    """Impose colonnes et types, et numérote les lignes ajoutées sans identifiant."""
    d = df.copy()
    for colonne in COLONNES:
        if colonne not in d.columns:
            d[colonne] = None
    d = d[COLONNES].reset_index(drop=True)
    for colonne in NUMERIQUES:
        d[colonne] = pd.to_numeric(d[colonne], errors="coerce").astype(float)
    for colonne in DATES:
        # Unité fixe : sinon pandas choisit la seconde ou la microseconde selon la saisie.
        d[colonne] = pd.to_datetime(d[colonne], errors="coerce", format="ISO8601").astype("datetime64[us]")
    for colonne in TEXTES:
        d[colonne] = d[colonne].where(d[colonne].notna(), "").astype(str).str.strip()
    d["ticker"] = d["ticker"].str.upper()
    ids = pd.to_numeric(d["id"], errors="coerce")
    suivant = int(ids.max()) + 1 if ids.notna().any() else 1
    for position in ids[ids.isna()].index:
        ids.loc[position] = suivant
        suivant += 1
    d["id"] = ids.astype("int64")
    return d


def journal_vide() -> pd.DataFrame:
    return typer(pd.DataFrame(columns=COLONNES))


def charger_journal(chemin: Path | None = None) -> pd.DataFrame:
    chemin = chemin or fichier_journal()
    if not chemin.exists():
        return journal_vide()
    return typer(pd.read_csv(chemin, dtype=str, keep_default_na=False))


def _pour_csv(df: pd.DataFrame) -> pd.DataFrame:
    sortie = typer(df)
    for colonne in DATES:
        sortie[colonne] = [d.strftime("%Y-%m-%d") if pd.notna(d) else "" for d in sortie[colonne]]
    return sortie


def sauvegarder_journal(df: pd.DataFrame, chemin: Path | None = None) -> Path:
    chemin = chemin or fichier_journal()
    ecrire_atomique(chemin, _pour_csv(df).to_csv(index=False))
    return chemin


def export_excel(df: pd.DataFrame) -> bytes:
    """CSV lisible directement par Excel en français (point-virgule, virgule décimale)."""
    return _pour_csv(df).to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")


def ajouter_trade(df: pd.DataFrame, *, compte: str, enveloppe: str, ticker: str, date_entree: Any,
                  prix_entree: float, quantite: float, stop_initial: float, objectif: float | None = None,
                  frais_entree: float = 0.0, nom: str = "", setup: str = "", commentaire: str = "") -> pd.DataFrame:
    ticker = (ticker or "").strip().upper()
    if not ticker:
        raise ValueError("Indique le symbole du titre.")
    if prix_entree <= 0 or quantite <= 0:
        raise ValueError("Le prix d'entrée et la quantité doivent être supérieurs à zéro.")
    if not 0 < stop_initial < prix_entree:
        raise ValueError("Le stop initial doit être sous le prix d'entrée : pas de trade sans stop.")
    if objectif is not None and objectif <= prix_entree:
        raise ValueError("L'objectif doit être au-dessus du prix d'entrée.")
    if frais_entree < 0:
        raise ValueError("Les frais ne peuvent pas être négatifs.")
    nouveau = pd.DataFrame([{
        "id": None, "compte": compte, "enveloppe": enveloppe, "ticker": ticker, "nom": nom, "setup": setup,
        "date_entree": pd.Timestamp(date_entree), "prix_entree": prix_entree, "quantite": quantite,
        "stop_initial": stop_initial, "objectif": objectif, "frais_entree": frais_entree,
        "date_sortie": None, "prix_sortie": None, "frais_sortie": None, "motif_sortie": "",
        "discipline": None, "commentaire": commentaire,
    }])
    if df.empty:
        return typer(nouveau)
    return typer(pd.concat([typer(df), typer(nouveau).assign(id=np.nan)], ignore_index=True))


def cloturer_trade(df: pd.DataFrame, identifiant: int, *, date_sortie: Any, prix_sortie: float,
                   frais_sortie: float = 0.0, motif: str = "", discipline: float | None = None) -> pd.DataFrame:
    d = typer(df)
    masque = d["id"] == int(identifiant)
    if not masque.any():
        raise ValueError("Trade introuvable.")
    ligne = d[masque].iloc[0]
    if pd.notna(ligne["prix_sortie"]):
        raise ValueError("Ce trade est déjà clôturé.")
    if prix_sortie <= 0:
        raise ValueError("Le prix de sortie doit être supérieur à zéro.")
    if frais_sortie < 0:
        raise ValueError("Les frais ne peuvent pas être négatifs.")
    date_sortie = pd.Timestamp(date_sortie)
    if pd.notna(ligne["date_entree"]) and date_sortie < ligne["date_entree"]:
        raise ValueError("La date de sortie précède la date d'entrée.")
    d.loc[masque, "date_sortie"] = date_sortie
    d.loc[masque, "prix_sortie"] = float(prix_sortie)
    d.loc[masque, "frais_sortie"] = float(frais_sortie)
    d.loc[masque, "motif_sortie"] = motif
    d.loc[masque, "discipline"] = np.nan if discipline is None else float(discipline)
    return typer(d)


def enrichir(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute statut, résultat net, risque initial, multiple de R et durée."""
    d = typer(df)
    ferme = d["prix_sortie"].notna()
    d["statut"] = np.where(ferme, "Clôturé", "Ouvert")
    d["frais_total"] = d["frais_entree"].fillna(0) + d["frais_sortie"].fillna(0)
    d["pnl_brut"] = (d["prix_sortie"] - d["prix_entree"]) * d["quantite"]
    d["pnl_net"] = d["pnl_brut"] - d["frais_total"]
    d["risque_initial"] = (d["prix_entree"] - d["stop_initial"]) * d["quantite"]
    d["r_multiple"] = d["pnl_net"] / d["risque_initial"].where(d["risque_initial"] > 0)
    d["duree_jours"] = (d["date_sortie"] - d["date_entree"]).dt.days
    d["montant_investi"] = d["prix_entree"] * d["quantite"]
    return d


def _pire_serie(resultats: pd.Series) -> int:
    pire = courante = 0
    for valeur in resultats:
        courante = courante + 1 if valeur <= 0 else 0
        pire = max(pire, courante)
    return pire


def statistiques(df: pd.DataFrame, compte: str | None = None) -> dict[str, Any]:
    d = enrichir(df)
    if compte:
        d = d[d["compte"] == compte]
    fermes = d[d["statut"] == "Clôturé"].sort_values(["date_sortie", "id"])
    stats: dict[str, Any] = {"n_trades": len(fermes), "n_ouverts": int((d["statut"] == "Ouvert").sum())}
    if fermes.empty:
        return stats
    pnl = fermes["pnl_net"]
    gains, pertes = pnl[pnl > 0], pnl[pnl <= 0]
    courbe = pnl.cumsum()
    sommet = courbe.cummax().clip(lower=0)
    if pertes.sum() < 0:
        facteur = float(gains.sum() / abs(pertes.sum()))
    else:
        facteur = math.inf if len(gains) else math.nan
    stats.update({
        "taux_reussite": len(gains) / len(fermes) * 100,
        "gain_moyen": float(gains.mean()) if len(gains) else 0.0,
        "perte_moyenne": float(pertes.mean()) if len(pertes) else 0.0,
        "esperance": float(pnl.mean()),
        "esperance_r": float(fermes["r_multiple"].mean()),
        "facteur_profit": facteur,
        "resultat_net": float(pnl.sum()),
        "frais_totaux": float(fermes["frais_total"].sum()),
        "baisse_max": float((sommet - courbe).max()),
        "pire_serie": _pire_serie(pnl),
        "duree_moyenne": float(fermes["duree_jours"].mean()),
        "discipline_moyenne": float(fermes["discipline"].mean()) if fermes["discipline"].notna().any() else math.nan,
    })
    return stats


def courbe_resultats(df: pd.DataFrame, compte: str | None = None) -> pd.DataFrame:
    d = enrichir(df)
    if compte:
        d = d[d["compte"] == compte]
    fermes = d[d["statut"] == "Clôturé"].sort_values(["date_sortie", "id"])
    return pd.DataFrame({"date": fermes["date_sortie"].values, "resultat": fermes["pnl_net"].values,
                         "cumul": fermes["pnl_net"].cumsum().values, "ticker": fermes["ticker"].values})


def verdict(stats: dict[str, Any]) -> tuple[str, str]:
    """(niveau, message) : un retour honnête sur le système de trading."""
    n = stats.get("n_trades", 0)
    if n == 0:
        return ("info", "Aucun trade clôturé pour l'instant. Commence en mode papier : 20 à 30 trades notés "
                        "ici avant d'engager de l'argent réel.")
    if n < 20:
        return ("info", f"{n} trade(s) clôturé(s) : beaucoup trop peu pour conclure, dans un sens comme dans "
                        "l'autre. Il en faut au moins 20 à 30. Continue à tout noter, surtout les pertes.")
    if stats["esperance"] <= 0:
        return ("erreur", f"Sur {n} trades, ta méthode perd en moyenne {fmt.euros(-stats['esperance'])} par trade, "
                          "frais compris. Repasse en mode papier, relis tes pertes et vérifie que tu as respecté "
                          "tes règles avant d'aller plus loin.")
    if stats["facteur_profit"] < 1.3:
        return ("avertissement", f"Légèrement gagnant sur {n} trades, mais la marge est mince : une mauvaise "
                                 "série peut tout effacer. Compare avec un simple ETF monde sur la même période.")
    return ("succes", f"Méthode gagnante sur {n} trades, frais compris. Garde la même taille de risque et continue "
                      "à te comparer à un simple ETF monde : c'est ta vraie référence.")
