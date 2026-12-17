"""Indicateurs techniques et lecture automatique d'un graphique.

Tout est calculé à partir des cours quotidiens. Les « signaux » sont
descriptifs : ils disent ce que montre le graphique, jamais ce qu'il faut
acheter. Une configuration n'est qu'un point de départ pour un plan écrit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from noyau import format as fmt

NAN = float("nan")


# --------------------------------------------------------------------------
# Indicateurs de base
# --------------------------------------------------------------------------


def sma(serie: pd.Series, n: int) -> pd.Series:
    """Moyenne mobile simple sur n séances."""
    return serie.rolling(n, min_periods=n).mean()


def ema(serie: pd.Series, n: int) -> pd.Series:
    """Moyenne mobile exponentielle sur n séances."""
    return serie.ewm(span=n, adjust=False, min_periods=n).mean()


def rsi(cloture: pd.Series, n: int = 14) -> pd.Series:
    """RSI de Wilder (0 à 100). Au-dessus de 70 : surachat ; sous 30 : survente."""
    delta = cloture.diff()
    hausse = delta.clip(lower=0)
    baisse = -delta.clip(upper=0)
    moy_hausse = hausse.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    moy_baisse = baisse.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    with np.errstate(divide="ignore", invalid="ignore"):
        valeur = 100 - 100 / (1 + moy_hausse / moy_baisse)
    valeur = valeur.where(moy_baisse != 0, 100.0)
    valeur = valeur.where(~((moy_hausse == 0) & (moy_baisse == 0)), 50.0)
    return valeur.where(moy_hausse.notna())


def atr(haut: pd.Series, bas: pd.Series, cloture: pd.Series, n: int = 14) -> pd.Series:
    """Average True Range : amplitude moyenne d'une séance, en unités de prix."""
    precedente = cloture.shift(1)
    vrai_range = pd.concat([haut - bas, (haut - precedente).abs(), (bas - precedente).abs()], axis=1).max(axis=1)
    return vrai_range.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def bollinger(cloture: pd.Series, n: int = 20, k: float = 2.0) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Bandes de Bollinger : (basse, milieu, haute)."""
    milieu = sma(cloture, n)
    ecart = cloture.rolling(n, min_periods=n).std(ddof=0)
    return milieu - k * ecart, milieu, milieu + k * ecart


def macd(cloture: pd.Series, rapide: int = 12, lente: int = 26, signal: int = 9) -> tuple[pd.Series, pd.Series, pd.Series]:
    """MACD : (ligne MACD, ligne de signal, histogramme)."""
    ligne = ema(cloture, rapide) - ema(cloture, lente)
    ligne_signal = ligne.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return ligne, ligne_signal, ligne - ligne_signal


# --------------------------------------------------------------------------
# Performances
# --------------------------------------------------------------------------


def variation_jour(cloture: pd.Series) -> float:
    s = cloture.dropna()
    if len(s) < 2:
        return NAN
    return (s.iloc[-1] / s.iloc[-2] - 1) * 100


def variation_depuis(cloture: pd.Series, decalage: pd.DateOffset) -> float:
    """Variation en % depuis une date passée (calendaire : marche aussi pour la crypto)."""
    s = cloture.dropna()
    if len(s) < 2:
        return NAN
    cible = s.index[-1] - decalage
    if cible < s.index[0]:
        return NAN
    reference = s.loc[:cible]
    if reference.empty:
        return NAN
    return (s.iloc[-1] / reference.iloc[-1] - 1) * 100


def variation_annee(cloture: pd.Series) -> float:
    """Variation depuis le 1er janvier (dernière clôture de l'année précédente)."""
    s = cloture.dropna()
    if s.empty:
        return NAN
    avant = s[s.index.year < s.index[-1].year]
    if avant.empty:
        return NAN
    return (s.iloc[-1] / avant.iloc[-1] - 1) * 100


def base_100(series: dict[str, pd.Series], debut: pd.Timestamp) -> pd.DataFrame:
    """Rebase plusieurs séries à 100 à une même date pour les comparer sur un seul axe."""
    colonnes = {}
    for nom, serie in series.items():
        s = serie.dropna()
        s = s[s.index >= debut]
        if len(s) >= 2:
            colonnes[nom] = s / s.iloc[0] * 100
    return pd.DataFrame(colonnes)


# --------------------------------------------------------------------------
# Lecture d'un graphique
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Signal:
    code: str
    libelle: str
    ton: str  # "positif", "neutre" ou "prudence"
    explication: str


def _derniere(serie: pd.Series) -> float:
    s = serie.dropna()
    return float(s.iloc[-1]) if len(s) else NAN


def classer_tendance(cours: float, mm50: float, mm200: float) -> str:
    if any(math.isnan(x) for x in (cours, mm50, mm200)):
        return "Indéterminée"
    if cours > mm200 and mm50 > mm200:
        return "Haussière"
    if cours < mm200 and mm50 < mm200:
        return "Baissière"
    return "Mixte"


def analyser(df: pd.DataFrame) -> dict[str, Any]:
    """Calcule les indicateurs du dernier jour et détecte les configurations."""
    cloture = df["Close"].astype(float)
    cours = _derniere(cloture)
    mm20, mm50, mm200 = (_derniere(sma(cloture, n)) for n in (20, 50, 200))
    valeur_rsi = _derniere(rsi(cloture))
    valeur_atr = _derniere(atr(df["High"], df["Low"], cloture))
    un_an = cloture[cloture.index >= cloture.index[-1] - pd.DateOffset(years=1)]
    plus_haut, plus_bas = float(un_an.max()), float(un_an.min())
    rendements = np.log(cloture / cloture.shift(1)).dropna()
    volatilite = float(rendements.tail(20).std() * np.sqrt(252) * 100) if len(rendements) >= 20 else NAN

    volume = df["Volume"].astype(float)
    ratio_volume = NAN
    if volume.tail(21).gt(0).all():
        moyenne = volume.iloc[-21:-1].mean()
        ratio_volume = float(volume.iloc[-1] / moyenne) if moyenne > 0 else NAN

    analyse: dict[str, Any] = {
        "cours": cours,
        "date": cloture.index[-1],
        "var_1j": variation_jour(cloture),
        "var_1s": variation_depuis(cloture, pd.DateOffset(weeks=1)),
        "var_1m": variation_depuis(cloture, pd.DateOffset(months=1)),
        "var_ytd": variation_annee(cloture),
        "var_1a": variation_depuis(cloture, pd.DateOffset(years=1)),
        "mm20": mm20,
        "mm50": mm50,
        "mm200": mm200,
        "au_dessus_mm200": None if math.isnan(mm200) else bool(cours > mm200),
        "ecart_mm200_pct": NAN if math.isnan(mm200) else (cours / mm200 - 1) * 100,
        "tendance": classer_tendance(cours, mm50, mm200),
        "rsi": valeur_rsi,
        "atr": valeur_atr,
        "atr_pct": valeur_atr / cours * 100 if cours else NAN,
        "plus_haut_1a": plus_haut,
        "plus_bas_1a": plus_bas,
        "ecart_plus_haut_pct": (cours / plus_haut - 1) * 100 if plus_haut else NAN,
        "volatilite_pct": volatilite,
        "ratio_volume": ratio_volume,
    }
    analyse["signaux"] = detecter_signaux(df, analyse)
    return analyse


def detecter_signaux(df: pd.DataFrame, a: dict[str, Any]) -> list[Signal]:
    signaux: list[Signal] = []
    cloture = df["Close"].astype(float)
    cours, mm20, mm50, mm200 = a["cours"], a["mm20"], a["mm50"], a["mm200"]
    valeur_rsi, atr_pct = a["rsi"], a["atr_pct"]

    if a["tendance"] == "Haussière":
        signaux.append(Signal("tendance_haussiere", "Tendance haussière", "positif",
                              "Cours au-dessus des moyennes 50 et 200 jours, la 50 au-dessus de la 200."))
        if (not math.isnan(valeur_rsi) and valeur_rsi <= 45) or (not math.isnan(mm20) and cours <= mm20):
            signaux.append(Signal("repli", "Repli en tendance haussière", "positif",
                                  "Le titre recule dans une tendance de fond haussière (pullback). "
                                  "Attendre un signal de reprise avant d'entrer, stop sous le plus bas du repli."))
    elif a["tendance"] == "Baissière":
        signaux.append(Signal("tendance_baissiere", "Tendance baissière", "prudence",
                              "Cours sous les moyennes 50 et 200 jours : acheter ici, c'est aller contre le courant."))

    if len(cloture) > 21:
        plus_haut_20 = df["High"].iloc[-21:-1].max()
        plus_bas_20 = df["Low"].iloc[-21:-1].min()
        if cours > plus_haut_20:
            confirme = not math.isnan(a["ratio_volume"]) and a["ratio_volume"] >= 1.2
            signaux.append(Signal("cassure_20j", "Cassure du plus haut 20 jours", "positif",
                                  "Clôture au-dessus du plus haut des 20 dernières séances"
                                  + (", avec un volume supérieur à la moyenne." if confirme
                                     else ". Volume non confirmé : cassure moins fiable.")))
        elif cours < plus_bas_20:
            signaux.append(Signal("plus_bas_20j", "Plus bas sur 20 jours", "prudence",
                                  "Clôture sous le plus bas des 20 dernières séances : pression vendeuse."))

    if not math.isnan(valeur_rsi):
        if valeur_rsi >= 70:
            signaux.append(Signal("surachat", f"Surachat (RSI {valeur_rsi:.0f})", "prudence",
                                  "Forte hausse récente : acheter maintenant expose à un repli. Mieux vaut attendre."))
        elif valeur_rsi <= 30:
            signaux.append(Signal("survente", f"Survente (RSI {valeur_rsi:.0f})", "neutre",
                                  "Forte baisse récente. En tendance baissière, une survente peut durer longtemps."))

    ecart = (sma(cloture, 50) - sma(cloture, 200)).dropna()
    if len(ecart) >= 11:
        avant, maintenant = ecart.iloc[-11], ecart.iloc[-1]
        if avant < 0 < maintenant:
            signaux.append(Signal("croisement_dore", "Croisement doré récent", "positif",
                                  "La moyenne 50 jours vient de passer au-dessus de la 200 jours."))
        elif avant > 0 > maintenant:
            signaux.append(Signal("croisement_mortel", "Croisement mortel récent", "prudence",
                                  "La moyenne 50 jours vient de passer sous la 200 jours."))

    if not math.isnan(atr_pct) and atr_pct >= 4:
        signaux.append(Signal("volatil", "Très volatil", "prudence",
                              f"Une séance fait en moyenne {fmt.pct(atr_pct, signe=False)} d'amplitude : "
                              "stop plus large, donc position plus petite."))
    return signaux


# --------------------------------------------------------------------------
# Climat de marché
# --------------------------------------------------------------------------


def lecture_vix(vix: float) -> str:
    if vix < 15:
        return "marché très calme"
    if vix < 20:
        return "marché calme"
    if vix < 25:
        return "nervosité modérée"
    if vix < 30:
        return "nervosité élevée"
    return "stress sur les marchés"


def climat_marche(analyses: dict[str, dict[str, Any]], references: list[str],
                  noms: dict[str, str], vix: float | None = None) -> dict[str, Any]:
    """Synthèse simple : combien de grands indices sont au-dessus de leur moyenne 200 jours ?"""
    retenus = [(t, analyses[t]) for t in references
               if t in analyses and analyses[t].get("au_dessus_mm200") is not None]
    if not retenus:
        return {"niveau": "Indéterminé", "resume": "Pas assez d'historique pour juger la tendance de fond.",
                "raisons": []}
    hausse = sum(1 for _, a in retenus if a["au_dessus_mm200"])
    raisons = [
        f"{noms.get(t, t)} {'au-dessus' if a['au_dessus_mm200'] else 'en dessous'} de sa moyenne "
        f"200 jours ({fmt.pct(a['ecart_mm200_pct'])})"
        for t, a in retenus
    ]
    vix_connu = vix is not None and not math.isnan(vix)
    if vix_connu:
        raisons.append(f"VIX à {fmt.nombre(vix, 1)} : {lecture_vix(vix)}")
    ratio = hausse / len(retenus)
    if ratio >= 2 / 3 and (not vix_connu or vix < 25):
        niveau = "Favorable"
        resume = ("La tendance de fond est haussière sur la plupart des grands indices : "
                  "les achats en swing vont dans le sens du marché.")
    elif ratio <= 1 / 3 or (vix_connu and vix >= 30):
        niveau = "Défavorable"
        resume = ("La plupart des indices sont sous leur moyenne 200 jours, ou la peur domine. "
                  "En swing : patience et positions réduites. Le plan d'épargne mensuel, lui, continue.")
    else:
        niveau = "Mitigé"
        resume = "Signaux contradictoires : en swing, sois sélectif et réduis la taille des positions."
    return {"niveau": niveau, "resume": resume, "raisons": raisons, "indices_haussiers": hausse,
            "indices_total": len(retenus)}
