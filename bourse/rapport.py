"""Rapports en texte (Markdown), sans interface : point de marché et revue du journal.

Utilisé par les compétences Claude (/point-marche, /revue-trading) et
utilisable seul dans un terminal :

    python rapport.py marche            # cours Yahoo Finance
    python rapport.py marche --demo     # données simulées
    python rapport.py journal           # tous les comptes
    python rapport.py journal --compte Réel
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from noyau import config, donnees, horaires, indicateurs, journal
from noyau import format as fmt

def _table(entetes: list[str], lignes: list[list[str]]) -> str:
    """Tableau Markdown simple, précédé d'une ligne vide (sinon certains lecteurs l'ignorent)."""
    tete = "| " + " | ".join(entetes) + " |"
    separateur = "|" + "|".join("---" for _ in entetes) + "|"
    corps = ["| " + " | ".join(ligne) + " |" for ligne in lignes]
    return "\n".join(["", tete, separateur, *corps])


def _cours(valeur: float) -> str:
    if valeur is None or math.isnan(valeur):
        return "—"
    return fmt.nombre(valeur, 2 if abs(valeur) < 10_000 else 0)


# --------------------------------------------------------------------------
# Point de marché
# --------------------------------------------------------------------------

def rapport_marche(parametres: dict[str, Any], demo: bool, maintenant: datetime | None = None) -> str:
    maintenant = maintenant or datetime.now(timezone.utc)
    marches = parametres["listes"]["marches"]
    swing = parametres["listes"]["swing"]
    noms = {ligne["ticker"]: ligne.get("nom") or ligne["ticker"] for ligne in marches + swing}
    tickers = [ligne["ticker"] for ligne in marches + swing]
    tickers += [t for t in config.INDICES_CLIMAT + ["^VIX"] if t not in tickers]

    series, manquants = donnees.recuperer(tickers, demo=demo)
    analyses = {t: indicateurs.analyser(df) for t, df in series.items() if len(df) >= 2}
    vix = analyses.get("^VIX", {}).get("cours")
    climat = indicateurs.climat_marche(analyses, config.INDICES_CLIMAT, noms, vix)

    dates = [a["date"] for a in analyses.values()]
    derniere = max(dates).strftime("%d/%m/%Y") if dates else "—"
    fuseau = parametres.get("fuseau_horaire", "Europe/Paris")
    morceaux = [f"# Point de marché du {maintenant.astimezone(ZoneInfo(fuseau)):%d/%m/%Y}",
                f"Dernière clôture disponible : {derniere}. Source : "
                + ("**données simulées (mode démonstration)**." if demo else "Yahoo Finance, cours différés.")]

    total = climat.get("indices_total")
    compte = f" ({climat['indices_haussiers']} indice(s) sur {total} au-dessus de leur moyenne 200 jours)" if total else ""
    morceaux += [f"## Climat : {climat['niveau']}{compte}", climat["resume"], ""]
    morceaux += [f"- {raison}" for raison in climat.get("raisons", [])]

    morceaux.append("\n## Marchés")
    categories: dict[str, list[list[str]]] = {}
    for ligne in marches:
        a = analyses.get(ligne["ticker"])
        if not a:
            continue
        categories.setdefault(ligne.get("categorie") or "Autres", []).append([
            noms[ligne["ticker"]], _cours(a["cours"]), fmt.pct(a["var_1j"]), fmt.pct(a["var_1s"]),
            fmt.pct(a["var_1m"]), fmt.pct(a["var_ytd"]), a["tendance"],
        ])
    for categorie, lignes in categories.items():
        morceaux += [f"\n### {categorie}",
                     _table(["Marché", "Cours", "1 j", "1 sem.", "1 mois", "Depuis janv.", "Tendance"], lignes)]

    morceaux.append("\n## Liste de suivi swing")
    lignes_swing = []
    for ligne in swing:
        a = analyses.get(ligne["ticker"])
        if not a:
            continue
        signaux = ", ".join(s.libelle for s in a["signaux"]) or "—"
        lignes_swing.append([noms[ligne["ticker"]], _cours(a["cours"]), fmt.pct(a["var_1s"]), a["tendance"],
                             fmt.nombre(a["rsi"], 0), fmt.pct(a["atr_pct"], signe=False), signaux])
    if lignes_swing:
        morceaux.append(_table(["Titre", "Cours", "1 sem.", "Tendance", "RSI", "ATR", "Signaux"], lignes_swing))
    morceaux.append("\nLes signaux décrivent la situation d'un titre ; ils ne prédisent rien. "
                    "Un trade n'existe que s'il a un plan écrit (entrée, stop, objectif, taille).")

    morceaux.append(f"\n## Horaires des places (heure locale, {fuseau})")
    lignes_places = [[p["place"], p["statut"], p["horaires_locaux"], p["prochain"]]
                     for p in horaires.etat_places(maintenant, fuseau)]
    morceaux.append(_table(["Place", "État", "Séance", "Prochain changement"], lignes_places))
    morceaux.append("Jours fériés non pris en compte.")

    if manquants:
        morceaux.append(f"\nSymboles sans données : {', '.join(manquants)}.")
    return "\n".join(morceaux) + "\n"


# --------------------------------------------------------------------------
# Revue du journal
# --------------------------------------------------------------------------

def _ids(serie: pd.Series) -> str:
    return ", ".join(f"n° {int(i)}" for i in serie) if len(serie) else "aucun"


def _bloc_statistiques(titre: str, stats: dict[str, Any]) -> list[str]:
    niveau, message = journal.verdict(stats)
    lignes = [f"## {titre}"]
    if not stats.get("n_trades"):
        return lignes + [f"{stats.get('n_ouverts', 0)} trade(s) ouvert(s), aucun clôturé.", message]
    lignes.append(_table(["Indicateur", "Valeur"], [
        ["Trades clôturés", str(stats["n_trades"])],
        ["Trades ouverts", str(stats["n_ouverts"])],
        ["Taux de réussite", fmt.pct(stats["taux_reussite"], signe=False)],
        ["Gain moyen / perte moyenne", f"{fmt.euros(stats['gain_moyen'])} / {fmt.euros(stats['perte_moyenne'])}"],
        ["Espérance par trade (frais compris)", f"{fmt.euros(stats['esperance'], signe=True)} "
                                                f"({fmt.nombre(stats['esperance_r'], 2, signe=True)} R)"],
        ["Facteur de profit", "∞" if math.isinf(stats["facteur_profit"]) else fmt.nombre(stats["facteur_profit"])],
        ["Résultat net", fmt.euros(stats["resultat_net"], signe=True)],
        ["Frais payés", fmt.euros(stats["frais_totaux"])],
        ["Baisse maximale", fmt.euros(stats["baisse_max"])],
        ["Pire série de pertes", str(stats["pire_serie"])],
        ["Durée moyenne", f"{fmt.nombre(stats['duree_moyenne'], 1)} jours"],
        ["Discipline moyenne", "—" if math.isnan(stats["discipline_moyenne"])
         else f"{fmt.nombre(stats['discipline_moyenne'], 1)} / 5"],
    ]))
    lignes.append(f"\n**Verdict ({niveau})** : {message}")
    return lignes


def _controles(d: pd.DataFrame, parametres: dict[str, Any]) -> list[str]:
    """Respect des règles du guide, trade par trade."""
    trading = parametres["trading"]
    capital = float(trading["capital"])
    risque_max = capital * float(trading["risque_pct"]) / 100
    lignes = ["## Respect des règles",
              f"Capital de trading déclaré : {fmt.euros(capital)}, risque maximal par trade : "
              f"{fmt.euros(risque_max)} (Paramètres)."]

    # Perte si le stop est touché : écart d'entrée au stop, plus les frais
    # d'entrée et de sortie (ceux de sortie estimés égaux à l'entrée si inconnus).
    frais_entree = d["frais_entree"].fillna(0)
    perte_au_stop = d["risque_initial"] + frais_entree + d["frais_sortie"].fillna(frais_entree)
    trop_risque = d.loc[perte_au_stop > risque_max * 1.05, "id"]
    ecart_stop = (d["prix_entree"] - d["stop_initial"]).where(d["prix_entree"] > d["stop_initial"])
    ratio = (d["objectif"] - d["prix_entree"]) / ecart_stop
    sans_objectif = d.loc[d["objectif"].isna(), "id"]
    ratio_faible = d.loc[ratio < 2, "id"]
    # Résultat hors frais, en R : sous −1,25 R, le stop a été déplacé ou le cours a ouvert en gap.
    r_brut = (d["prix_sortie"] - d["prix_entree"]) / ecart_stop
    sortie_sous_stop = d.loc[(d["statut"] == "Clôturé") & (r_brut < -1.25), "id"]
    discipline = d.loc[d["discipline"] <= 3, "id"]
    frais_r = (d["frais_total"] / d["risque_initial"].where(d["risque_initial"] > 0)).mean()
    ouverts = int((d["statut"] == "Ouvert").sum())

    controles = [
        ["Risque au stop > risque maximal (frais estimés compris)", _ids(trop_risque)],
        ["Gain visé < 2 fois le risque (avant frais)", _ids(ratio_faible)],
        ["Sans objectif noté", _ids(sans_objectif)],
        ["Perte hors frais au-delà de −1,25 R (stop déplacé ou gap ?)", _ids(sortie_sous_stop)],
        ["Discipline notée 3 ou moins", _ids(discipline)],
        ["Positions ouvertes (3 au maximum)", f"{ouverts}" + (" : au-dessus de la règle" if ouverts > 3 else "")],
        ["Frais moyens par trade, en R", "—" if pd.isna(frais_r) else fmt.nombre(frais_r, 2)],
    ]
    lignes.append(_table(["Contrôle", "Trades concernés"], controles))

    fermes = d[d["statut"] == "Clôturé"].copy()
    if not fermes.empty:
        fermes["mois"] = fermes["date_sortie"].dt.strftime("%Y-%m")
        par_mois = fermes.groupby("mois")["pnl_net"].sum()
        coupe_circuit = par_mois[par_mois <= -0.06 * capital]
        if len(coupe_circuit):
            lignes.append("\nMois où le coupe-circuit (−6 % du capital) aurait dû s'enclencher : "
                          + ", ".join(f"{m} ({fmt.euros(v, signe=True)})" for m, v in coupe_circuit.items()) + ".")
        lignes.append("\n### Par configuration")
        lignes_setup = []
        setups = fermes["setup"].replace("", pd.NA).fillna("Non renseignée")
        for setup, groupe in fermes.groupby(setups):
            lignes_setup.append([setup, str(len(groupe)),
                                 fmt.pct((groupe["pnl_net"] > 0).mean() * 100, signe=False),
                                 fmt.nombre(groupe["r_multiple"].mean(), 2, signe=True),
                                 fmt.euros(groupe["pnl_net"].sum(), signe=True)])
        lignes.append(_table(["Configuration", "Trades", "Réussite", "Espérance (R)", "Résultat"], lignes_setup))
    return lignes


def rapport_journal(parametres: dict[str, Any], compte: str | None = None) -> str:
    brut = journal.charger_journal()
    morceaux = ["# Revue du journal de trading"]
    if brut.empty:
        return "\n".join(morceaux + [journal.verdict({"n_trades": 0})[1]]) + "\n"
    d = journal.enrichir(brut)
    comptes = [compte] if compte else [c for c in journal.COMPTES if (d["compte"] == c).any()]
    for c in comptes:
        morceaux += _bloc_statistiques(f"Compte {c}", journal.statistiques(brut, c))
        morceaux.append("")
    selection = d[d["compte"].isin(comptes)] if comptes else d
    morceaux += _controles(selection, parametres)
    morceaux.append("\nRéférence : compare toujours le résultat réel avec un simple ETF monde acheté "
                    "sur la même période.")
    return "\n".join(morceaux) + "\n"


# --------------------------------------------------------------------------

def main(arguments: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description="Rapports du tableau de bord boursier, en Markdown.")
    sous = analyseur.add_subparsers(dest="rapport", required=True)
    marche = sous.add_parser("marche", help="point de marché : climat, marchés, liste de suivi, horaires")
    marche.add_argument("--demo", action="store_true", help="données simulées, sans internet")
    revue = sous.add_parser("journal", help="statistiques du journal et respect des règles")
    revue.add_argument("--compte", choices=journal.COMPTES, help="limiter à un compte")
    options = analyseur.parse_args(arguments)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parametres = config.charger_parametres()
    try:
        if options.rapport == "marche":
            texte = rapport_marche(parametres, demo=options.demo)
        else:
            texte = rapport_journal(parametres, options.compte)
    except donnees.ErreurDonnees as erreur:
        print(f"Données indisponibles : {erreur}\nAstuce : python rapport.py marche --demo", file=sys.stderr)
        return 2
    print(texte)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
