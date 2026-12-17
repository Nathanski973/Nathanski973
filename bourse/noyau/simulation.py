"""Projections d'épargne et simulations.

Les rendements utilisés sont des hypothèses, pas des promesses : la bourse
peut perdre 30 à 50 % en quelques mois. Ces outils servent à comprendre des
ordres de grandeur (effet du temps, poids des frais, dispersion des
résultats), pas à prédire un montant.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _taux_mensuel(rendement_pct: float, frais_pct: float = 0.0) -> float:
    net_annuel = (1 + rendement_pct / 100) * (1 - frais_pct / 100) - 1
    return (1 + net_annuel) ** (1 / 12) - 1


def projeter_dca(versement_mensuel: float, annees: float, rendement_pct: float, frais_pct: float = 0.2,
                 capital_initial: float = 0.0, inflation_pct: float = 0.0) -> pd.DataFrame:
    """Valeur d'un investissement programmé mois par mois (versement en début de mois)."""
    mois = max(int(round(annees * 12)), 0)
    taux = _taux_mensuel(rendement_pct, frais_pct)
    inflation = (1 + inflation_pct / 100) ** (1 / 12) - 1
    valeur = verse = float(capital_initial)
    lignes = [(0, verse, valeur, valeur)]
    for m in range(1, mois + 1):
        valeur = (valeur + versement_mensuel) * (1 + taux)
        verse += versement_mensuel
        lignes.append((m, verse, valeur, valeur / (1 + inflation) ** m))
    df = pd.DataFrame(lignes, columns=["mois", "verse", "valeur", "valeur_reelle"])
    df["annee"] = df["mois"] / 12
    return df


def impot_plus_value(valeur: float, verse: float, enveloppe: str, annees: float,
                     pfu_pct: float = 31.4, prelevements_sociaux_pct: float = 18.6) -> float:
    """Impôt dû si tout est retiré à l'horizon (règles françaises 2026).

    PEA de plus de 5 ans : seuls les prélèvements sociaux s'appliquent aux gains.
    PEA de moins de 5 ans et compte-titres : flat tax sur les gains.
    """
    gain = max(valeur - verse, 0.0)
    enveloppe = enveloppe.upper()
    if enveloppe == "PEA":
        taux = prelevements_sociaux_pct if annees >= 5 else pfu_pct
    elif enveloppe == "CTO":
        taux = pfu_pct
    else:
        taux = 0.0
    return gain * taux / 100


def monte_carlo_dca(versement_mensuel: float, annees: float, rendement_pct: float, volatilite_pct: float,
                    frais_pct: float = 0.2, capital_initial: float = 0.0, n_trajectoires: int = 2000,
                    graine: int = 42) -> dict[str, Any]:
    """Simule des milliers de trajectoires de marché pour voir la dispersion des résultats.

    Rendements mensuels log-normaux calibrés pour que le rendement annuel moyen
    soit `rendement_pct`. Les vrais marchés ont des krachs plus brutaux que ce
    modèle : la fourchette basse est plutôt optimiste.
    """
    mois = max(int(round(annees * 12)), 1)
    rng = np.random.default_rng(graine)
    net = (1 + rendement_pct / 100) * (1 - frais_pct / 100) - 1
    sigma = volatilite_pct / 100 / np.sqrt(12)
    mu = np.log(1 + net) / 12 - sigma**2 / 2
    facteurs = np.exp(rng.normal(mu, sigma, size=(n_trajectoires, mois)))
    valeurs = np.empty((n_trajectoires, mois + 1))
    valeurs[:, 0] = capital_initial
    courant = np.full(n_trajectoires, float(capital_initial))
    for t in range(mois):
        courant = (courant + versement_mensuel) * facteurs[:, t]
        valeurs[:, t + 1] = courant
    verse = capital_initial + versement_mensuel * np.arange(mois + 1)
    centiles = {p: np.percentile(valeurs, p, axis=0) for p in (5, 10, 25, 50, 75, 90)}
    tableau = pd.DataFrame({"mois": np.arange(mois + 1), "verse": verse,
                            **{f"p{p}": v for p, v in centiles.items()}})
    tableau["annee"] = tableau["mois"] / 12
    finales = valeurs[:, -1]
    return {
        "tableau": tableau,
        "finales": finales,
        "verse_total": float(verse[-1]),
        "proba_perte": float((finales < verse[-1]).mean()),
        "mediane": float(np.median(finales)),
        "p10": float(np.percentile(finales, 10)),
        "p90": float(np.percentile(finales, 90)),
    }


def effet_du_temps(versement_mensuel: float, ages_debut: list[int], age_fin: int, rendement_pct: float,
                   frais_pct: float = 0.2) -> pd.DataFrame:
    """Même effort mensuel, départs à des âges différents : ce que coûte d'attendre."""
    lignes = []
    for age in ages_debut:
        annees = max(age_fin - age, 0)
        fin = projeter_dca(versement_mensuel, annees, rendement_pct, frais_pct).iloc[-1]
        lignes.append({"age_debut": age, "annees": annees, "verse": fin["verse"], "valeur": fin["valeur"],
                       "gains": fin["valeur"] - fin["verse"]})
    return pd.DataFrame(lignes)


def impact_frais(versement_mensuel: float, annees: float, rendement_pct: float,
                 frais_annuels: tuple[float, ...] = (0.2, 0.5, 1.0, 2.0)) -> pd.DataFrame:
    """Valeur finale selon les frais annuels (un ETF à 0,2 % contre un fonds bancaire à 2 %)."""
    lignes = []
    reference = None
    for frais in frais_annuels:
        valeur = projeter_dca(versement_mensuel, annees, rendement_pct, frais).iloc[-1]["valeur"]
        reference = valeur if reference is None else reference
        lignes.append({"frais_pct": frais, "valeur": valeur, "manque_a_gagner": reference - valeur})
    return pd.DataFrame(lignes)


def repartition_mensuelle(budget: float, precaution_cible: float, precaution_actuelle: float,
                          part_trading_pct: float) -> dict[str, Any]:
    """Répartit l'épargne du mois selon la pyramide : précaution, puis long terme, puis trading.

    Phase 1 (précaution incomplète) : 60 % livret, 40 % ETF, trading en papier seulement.
    Phase 2 : le reste en ETF, une part plafonnée à 20 % pour le trading.
    """
    manque = max(precaution_cible - precaution_actuelle, 0.0)
    part_trading = min(max(part_trading_pct, 0.0), 20.0)
    if manque > 0:
        livret = min(budget * 0.6, manque)
        etf = budget - livret
        trading = 0.0
        phase = 1
        mois_restants = int(np.ceil(manque / livret)) if livret > 0 else None
    else:
        livret = 0.0
        trading = budget * part_trading / 100
        etf = budget - trading
        phase = 2
        mois_restants = 0
    return {"phase": phase, "livret": livret, "etf": etf, "trading": trading,
            "manque_precaution": manque, "mois_restants": mois_restants,
            "part_trading_retenue": part_trading}


def simuler_trades(capital: float, risque_pct: float, taux_reussite_pct: float, ratio_gain_risque: float,
                   n_trades: int = 100, frais_par_trade: float = 2.0, n_trajectoires: int = 300,
                   graine: int = 7) -> dict[str, Any]:
    """Rejoue n_trades sur de nombreuses trajectoires pour montrer la part de hasard.

    Chaque trade risque `risque_pct` % du capital courant : gagnant, il rapporte
    `ratio_gain_risque` fois ce risque ; perdant, il le coûte. Les frais
    (aller-retour) sont déduits à chaque trade.
    """
    rng = np.random.default_rng(graine)
    gagnants = rng.random((n_trajectoires, n_trades)) < taux_reussite_pct / 100
    courbes = np.empty((n_trajectoires, n_trades + 1))
    courbes[:, 0] = capital
    courant = np.full(n_trajectoires, float(capital))
    for t in range(n_trades):
        risque = courant * risque_pct / 100
        resultat = np.where(gagnants[:, t], risque * ratio_gain_risque, -risque) - frais_par_trade
        courant = np.maximum(courant + resultat, 0.0)
        courbes[:, t + 1] = courant
    sommets = np.maximum.accumulate(courbes, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        baisses = np.where(sommets > 0, 1 - courbes / sommets, 0.0)
    finales = courbes[:, -1]
    risque_initial = capital * risque_pct / 100
    frais_r = frais_par_trade / risque_initial if risque_initial > 0 else float("inf")
    return {
        "courbes": courbes,
        "finales": finales,
        "mediane": float(np.median(finales)),
        "proba_perte": float((finales < capital).mean()),
        "baisse_max_mediane_pct": float(np.median(baisses.max(axis=1)) * 100),
        "frais_r": frais_r,
    }
