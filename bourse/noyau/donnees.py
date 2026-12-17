"""Récupération des cours : Yahoo Finance (via yfinance) ou données de démonstration.

Yahoo Finance est gratuit mais non officiel : les cours sont différés
d'environ 15 minutes et le service limite parfois le nombre de requêtes.
Le mode démo génère des séries simulées, utiles pour découvrir l'outil hors
ligne. Il est toujours signalé à l'écran : une donnée simulée ne doit jamais
passer pour une donnée réelle.
"""

from __future__ import annotations

import logging
import time
import zlib
from collections.abc import Iterable

import numpy as np
import pandas as pd

COLONNES = ["Open", "High", "Low", "Close", "Volume"]
PAUSE_RELANCE = 1.0  # secondes d'attente avant de redemander les symboles manquants


class ErreurDonnees(RuntimeError):
    """Aucune donnée exploitable n'a pu être récupérée."""


def symboles(tickers: Iterable[str]) -> list[str]:
    """Symboles uniques, nettoyés et en majuscules (comme les renvoie yfinance)."""
    return sorted({str(t).strip().upper() for t in tickers if str(t).strip()})


# --------------------------------------------------------------------------
# Yahoo Finance
# --------------------------------------------------------------------------


def _nettoyer(df: pd.DataFrame) -> pd.DataFrame | None:
    """Ramène un tableau de cours au format OHLCV standard, ou None s'il est vide."""
    df = df.copy()
    df.columns = [str(c).strip().title() for c in df.columns]
    if "Close" not in df.columns and "Adj Close" in df.columns:
        df["Close"] = df["Adj Close"]
    if "Close" not in df.columns:
        return None
    for colonne in ("Open", "High", "Low"):
        if colonne not in df.columns:
            df[colonne] = df["Close"]
    if "Volume" not in df.columns:
        df["Volume"] = np.nan
    df = df[COLONNES].apply(pd.to_numeric, errors="coerce")
    df = df.dropna(subset=["Close"])
    if df.empty:
        return None
    index = pd.DatetimeIndex(pd.to_datetime(df.index))
    if index.tz is not None:
        index = index.tz_localize(None)
    df.index = index
    df = df[~df.index.duplicated(keep="last")].sort_index()
    for colonne in ("Open", "High", "Low"):
        df[colonne] = df[colonne].fillna(df["Close"])
    df.index.name = "Date"
    return df


def normaliser_telechargement(brut: pd.DataFrame | None, tickers: Iterable[str]) -> dict[str, pd.DataFrame]:
    """Transforme la sortie de `yf.download` en {symbole: tableau OHLCV}.

    Gère les deux dispositions de colonnes de yfinance (symbole en premier ou
    en second niveau) ainsi que l'ancien format à un seul niveau.
    """
    resultat: dict[str, pd.DataFrame] = {}
    demandes = symboles(tickers)
    if brut is None or brut.empty or not demandes:
        return resultat

    if isinstance(brut.columns, pd.MultiIndex):
        niveaux = [set(map(str, brut.columns.get_level_values(i))) for i in range(brut.columns.nlevels)]
        niveau = max(range(len(niveaux)), key=lambda i: len(niveaux[i] & set(demandes)))
        for ticker in demandes:
            if ticker not in niveaux[niveau]:
                continue
            propre = _nettoyer(brut.xs(ticker, axis=1, level=niveau))
            if propre is not None:
                resultat[ticker] = propre
    elif len(demandes) == 1:
        propre = _nettoyer(brut)
        if propre is not None:
            resultat[demandes[0]] = propre
    return resultat


def telecharger_yahoo(tickers: Iterable[str], periode: str = "2y", intervalle: str = "1d") -> dict[str, pd.DataFrame]:
    """Télécharge l'historique quotidien de plusieurs symboles en une requête."""
    import yfinance as yf  # import local : le mode démo fonctionne sans yfinance

    demandes = symboles(tickers)
    if not demandes:
        return {}
    # Les échecs par symbole sont signalés dans l'interface, pas dans la console.
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)
    try:
        brut = yf.download(
            demandes,
            period=periode,
            interval=intervalle,
            auto_adjust=True,
            group_by="ticker",
            progress=False,
            threads=True,
        )
    except Exception as exc:  # yfinance peut lever des exceptions très variées
        raise ErreurDonnees(f"Yahoo Finance n'a pas répondu ({exc.__class__.__name__} : {exc}).") from exc
    donnees = normaliser_telechargement(brut, demandes)
    if not donnees:
        raise ErreurDonnees(
            "Yahoo Finance n'a renvoyé aucune donnée. Vérifie ta connexion internet, "
            "puis réessaie dans quelques minutes : le service limite parfois les requêtes."
        )
    return donnees


# --------------------------------------------------------------------------
# Mode démo : séries simulées, reproductibles d'un lancement à l'autre
# --------------------------------------------------------------------------

NIVEAUX_DEMO: dict[str, float] = {
    "^FCHI": 8000, "^STOXX50E": 5500, "^GDAXI": 24000, "^GSPC": 6800, "^NDX": 25000,
    "IWDA.AS": 110, "^N225": 50000, "^BVSP": 155000, "^VIX": 16, "^TNX": 4.1,
    "EURUSD=X": 1.17, "EURGBP=X": 0.87, "GC=F": 4200, "BZ=F": 64,
    "BTC-EUR": 80000, "ETH-EUR": 2700, "DCAM.PA": 5.6, "WPEA.PA": 6.1, "CW8.PA": 620,
    "PSP5.PA": 48, "MC.PA": 640, "AI.PA": 165, "TTE.PA": 56, "SU.PA": 230, "AIR.PA": 200,
    "SAN.PA": 85, "BNP.PA": 78, "SAP.DE": 210, "ASML.AS": 900,
}

ETF_LARGES = {"IWDA.AS", "DCAM.PA", "WPEA.PA", "CW8.PA", "PSP5.PA"}


def _volatilite_demo(ticker: str) -> float:
    if ticker.endswith("=X"):
        return 0.07
    if ticker.endswith(("-EUR", "-USD")):
        return 0.55
    if ticker.endswith("=F"):
        return 0.25
    if ticker.startswith("^") or ticker in ETF_LARGES:
        return 0.15
    return 0.24


def generer_demo(ticker: str, seances: int = 520, fin: pd.Timestamp | None = None) -> pd.DataFrame:
    """Série OHLCV simulée, toujours identique pour un même symbole et une même date."""
    ticker = ticker.strip().upper()
    graine = zlib.crc32(ticker.encode("utf-8"))
    rng = np.random.default_rng(graine)
    fin = (fin or pd.Timestamp.today()).normalize()
    crypto = ticker.endswith(("-EUR", "-USD"))
    if crypto:
        dates = pd.date_range(end=fin, periods=int(seances * 365 / 252), freq="D")
    else:
        dates = pd.bdate_range(end=fin, periods=seances)
    n = len(dates)
    niveau = float(NIVEAUX_DEMO.get(ticker, 20 + graine % 180))

    if ticker in ("^VIX", "^TNX"):
        # Séries « de niveau » qui reviennent vers leur moyenne.
        sigma = niveau * (0.07 if ticker == "^VIX" else 0.012)
        cloture = np.empty(n)
        cloture[0] = niveau * rng.uniform(0.85, 1.15)
        for i in range(1, n):
            choc = sigma * rng.standard_t(4) / np.sqrt(2)
            cloture[i] = max(cloture[i - 1] + 0.04 * (niveau - cloture[i - 1]) + choc, niveau * 0.4)
        bruit = sigma * 0.4
        ouverture = np.concatenate([[cloture[0]], cloture[:-1]]) + rng.normal(0, bruit, n)
        haut = np.maximum(ouverture, cloture) + np.abs(rng.normal(0, bruit, n))
        bas = np.minimum(ouverture, cloture) - np.abs(rng.normal(0, bruit, n))
        volume = np.zeros(n)
    else:
        vol = _volatilite_demo(ticker)
        vol_j = vol / np.sqrt(252)
        t = np.arange(n)
        # Une dérive qui ondule : tendances, replis et retournements, comme en vrai.
        # Son amplitude suit la volatilité, pour que l'euro-dollar ne bouge pas comme le bitcoin.
        base = 0.0 if ticker.endswith("=X") else 0.06
        amplitude = vol * rng.uniform(0.8, 2.0)
        derive = (base + amplitude * np.sin(2 * np.pi * t / rng.uniform(180, 400) + rng.uniform(0, 2 * np.pi))) / 252
        # Queues épaisses (loi de Student), bornées pour éviter des séances irréalistes.
        chocs = np.clip(rng.standard_t(4, size=n), -4, 4) / np.sqrt(2) * vol_j
        rendements = derive - 0.5 * vol_j**2 + chocs
        rendements[0] = 0.0
        chemin = np.cumsum(rendements)
        cloture = niveau * np.exp(chemin - chemin[-1])
        ouverture = np.concatenate([[cloture[0]], cloture[:-1]]) * np.exp(rng.normal(0, vol_j * 0.3, n))
        haut = np.maximum(ouverture, cloture) * np.exp(np.abs(rng.normal(0, vol_j * 0.5, n)))
        bas = np.minimum(ouverture, cloture) * np.exp(-np.abs(rng.normal(0, vol_j * 0.5, n)))
        if ticker.endswith("=X"):
            volume = np.zeros(n)
        else:
            volume = rng.lognormal(np.log(1_000_000), 0.35, n) * (1 + 0.3 * np.abs(chocs) / vol_j)

    df = pd.DataFrame(
        {"Open": ouverture, "High": haut, "Low": bas, "Close": cloture, "Volume": volume},
        index=pd.DatetimeIndex(dates, name="Date"),
    )
    return df


def donnees_demo(tickers: Iterable[str], fin: pd.Timestamp | None = None) -> dict[str, pd.DataFrame]:
    return {t: generer_demo(t, fin=fin) for t in symboles(tickers)}


def _relancer(manquants: list[str], periode: str) -> dict[str, pd.DataFrame]:
    """Redemande une seule fois des symboles ; un nouvel échec ne fait pas perdre les cours déjà reçus."""
    time.sleep(PAUSE_RELANCE)
    try:
        return telecharger_yahoo(manquants, periode)
    except ErreurDonnees:
        return {}


def recuperer(tickers: Iterable[str], demo: bool = False, periode: str = "2y") -> tuple[dict[str, pd.DataFrame], list[str]]:
    """Renvoie (données par symbole, symboles introuvables).

    Yahoo oublie parfois un symbole pourtant valide : les manquants sont redemandés une fois.
    """
    demandes = symboles(tickers)
    donnees = donnees_demo(demandes) if demo else telecharger_yahoo(demandes, periode)
    manquants = [t for t in demandes if t not in donnees]
    if manquants:
        donnees.update(_relancer(manquants, periode))
        manquants = [t for t in demandes if t not in donnees]
    return donnees, manquants
