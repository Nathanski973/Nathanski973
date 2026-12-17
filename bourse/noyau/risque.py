"""Taille de position et gestion du risque, frais de courtage compris.

Le principe : on décide d'abord combien on accepte de perdre si le stop est
touché (par exemple 1 % du capital), puis on en déduit le nombre de titres.
Les frais d'achat et de vente sont comptés dans la perte : sur un petit
compte, ils pèsent lourd et c'est précisément ce que ce module rend visible.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from noyau import format as fmt

# Décret n° 2020-95 : sur un PEA, les frais d'un ordre passé en ligne sont
# plafonnés à 0,5 % de son montant (titres cotés dans l'UE / l'EEE).
PLAFOND_PEA_PCT = 0.5


@dataclass(frozen=True)
class ModeleFrais:
    """Frais d'un ordre : forfait fixe, éventuellement plafonné en %."""

    fixe: float = 1.0
    plafond_pct: float | None = None

    def pour(self, montant: float) -> float:
        if montant <= 0:
            return 0.0
        frais = self.fixe
        if self.plafond_pct is not None:
            frais = min(frais, montant * self.plafond_pct / 100)
        return frais


def modele_frais(enveloppe: str, frais_ordre: float = 1.0) -> ModeleFrais:
    plafond = PLAFOND_PEA_PCT if str(enveloppe).upper() == "PEA" else None
    return ModeleFrais(float(frais_ordre), plafond)


@dataclass
class ResultatPosition:
    quantite: float
    montant_investi: float
    part_capital_pct: float
    risque_autorise: float
    risque_par_titre: float
    frais_entree: float
    frais_sortie_stop: float
    perte_max: float
    perte_max_pct_capital: float
    part_frais_pct: float  # part des frais dans la perte maximale
    point_mort: float  # prix de vente à partir duquel le trade gagne de l'argent
    gain_objectif: float | None
    rr_brut: float | None
    rr_net: float | None
    limite_par: str  # "risque", "capital" ou "ligne"
    alertes: list[str] = field(default_factory=list)


def _quantite_max(possible: Callable[[float], bool], borne: float, fractions: bool) -> float:
    """Plus grande quantité q de [0, borne] telle que possible(q), pour un critère monotone."""
    if borne <= 0 or not math.isfinite(borne):
        return 0.0
    if fractions:
        if possible(borne):
            return math.floor(borne * 10_000) / 10_000
        bas, haut = 0.0, borne
        for _ in range(80):
            milieu = (bas + haut) / 2
            if possible(milieu):
                bas = milieu
            else:
                haut = milieu
        return math.floor(bas * 10_000) / 10_000
    bas, haut = 0, int(math.floor(borne))
    if haut == 0:
        return 0
    if possible(haut):
        return haut
    while haut - bas > 1:
        milieu = (bas + haut) // 2
        if possible(milieu):
            bas = milieu
        else:
            haut = milieu
    return bas


def stop_atr(entree: float, valeur_atr: float, multiple: float = 2.0) -> float:
    """Stop placé à `multiple` fois l'ATR sous le prix d'entrée."""
    return entree - multiple * valeur_atr


def objectif_r(entree: float, stop: float, multiple_r: float = 2.0) -> float:
    """Objectif placé à `multiple_r` fois le risque au-dessus de l'entrée."""
    return entree + multiple_r * (entree - stop)


def calculer_position(
    capital: float,
    risque_pct: float,
    entree: float,
    stop: float,
    objectif: float | None = None,
    frais: ModeleFrais | None = None,
    position_max_pct: float = 100.0,
    fractions: bool = False,
    atr: float | None = None,
) -> ResultatPosition:
    """Nombre de titres à acheter pour ne pas perdre plus que le risque autorisé.

    Achat uniquement (pas de vente à découvert) et sans effet de levier : la
    position ne peut jamais dépasser le capital.
    """
    frais = frais or ModeleFrais()
    if capital <= 0:
        raise ValueError("Le capital doit être supérieur à zéro.")
    if not 0 < risque_pct <= 100:
        raise ValueError("Le risque par trade doit être compris entre 0 et 100 %.")
    if entree <= 0 or stop <= 0:
        raise ValueError("Les prix doivent être supérieurs à zéro.")
    if stop >= entree:
        raise ValueError("Le stop doit être placé sous le prix d'entrée (achat uniquement).")
    if objectif is not None and objectif <= entree:
        raise ValueError("L'objectif doit être au-dessus du prix d'entrée.")

    risque_autorise = capital * risque_pct / 100
    risque_titre = entree - stop
    plafond_ligne = capital * min(position_max_pct, 100) / 100
    tolerance = 1e-9

    def perte(q: float) -> float:
        return q * risque_titre + frais.pour(q * entree) + frais.pour(q * stop)

    q_risque = _quantite_max(lambda q: perte(q) <= risque_autorise + tolerance, risque_autorise / risque_titre, fractions)
    q_capital = _quantite_max(lambda q: q * entree + frais.pour(q * entree) <= capital + tolerance, capital / entree, fractions)
    q_ligne = _quantite_max(lambda q: q * entree <= plafond_ligne + tolerance, plafond_ligne / entree, fractions)
    quantite = min(q_risque, q_capital, q_ligne)
    limite = "risque" if quantite == q_risque else ("capital" if quantite == q_capital else "ligne")

    montant = quantite * entree
    frais_entree = frais.pour(montant)
    frais_sortie = frais.pour(quantite * stop)
    perte_max = perte(quantite)
    part_frais = (frais_entree + frais_sortie) / perte_max * 100 if perte_max > 0 else 0.0
    point_mort = entree + (frais_entree + frais.pour(montant)) / quantite if quantite else math.nan

    gain = rr_brut = rr_net = None
    if objectif is not None:
        rr_brut = (objectif - entree) / risque_titre
        if quantite:
            gain = quantite * (objectif - entree) - frais_entree - frais.pour(quantite * objectif)
            rr_net = gain / perte_max if perte_max > 0 else None

    resultat = ResultatPosition(
        quantite=quantite,
        montant_investi=montant,
        part_capital_pct=montant / capital * 100,
        risque_autorise=risque_autorise,
        risque_par_titre=risque_titre,
        frais_entree=frais_entree,
        frais_sortie_stop=frais_sortie,
        perte_max=perte_max,
        perte_max_pct_capital=perte_max / capital * 100,
        part_frais_pct=part_frais,
        point_mort=point_mort,
        gain_objectif=gain,
        rr_brut=rr_brut,
        rr_net=rr_net,
        limite_par=limite,
    )
    resultat.alertes = _alertes(resultat, capital, entree, stop, frais, position_max_pct, atr)
    return resultat


def _alertes(r: ResultatPosition, capital: float, entree: float, stop: float, frais: ModeleFrais,
             position_max_pct: float, atr: float | None) -> list[str]:
    alertes: list[str] = []
    if r.quantite == 0:
        frais_un_titre = frais.pour(entree) + frais.pour(stop)
        if frais_un_titre >= r.risque_autorise:
            alertes.append(
                f"Les frais d'un aller-retour ({fmt.euros(frais_un_titre)}) dépassent à eux seuls ton risque "
                f"autorisé ({fmt.euros(r.risque_autorise)}). Ce trade n'a pas de sens à cette taille de compte : "
                "reste en mode papier le temps de constituer ton capital."
            )
        elif entree + frais.pour(entree) > capital:
            alertes.append("Le titre coûte plus cher que ton capital de trading : impossible d'en acheter un seul.")
        elif r.limite_par == "ligne":
            alertes.append(
                f"Un seul titre dépasse la part maximale autorisée par ligne ({fmt.pct(position_max_pct, 0, False)} "
                "du capital). Choisis un titre moins cher ou relève ce plafond en connaissance de cause."
            )
        else:
            alertes.append(
                f"Même un seul titre ferait perdre {fmt.euros(r.risque_par_titre + frais_un_titre)} si le stop "
                f"est touché, plus que ton risque autorisé ({fmt.euros(r.risque_autorise)}). Rapproche le stop "
                "si ton analyse le justifie, choisis un titre moins cher, ou passe ton tour."
            )
        return alertes

    if r.part_frais_pct > 20:
        alertes.append(
            f"Les frais représentent {fmt.pct(r.part_frais_pct, 0, False)} de ta perte maximale. À cette taille, "
            "ils mangent l'essentiel de ton avantage : augmente le capital de trading avant de trader pour de "
            "vrai, ou reste en mode papier."
        )
    if r.rr_net is not None and r.rr_net < 2:
        alertes.append(
            f"Gain potentiel net de frais = {fmt.nombre(r.rr_net, 1)} fois le risque. La méthode du guide "
            "demande au moins 2 : vise plus loin si le graphique le justifie, sinon passe ton tour."
        )
    if atr is not None and math.isfinite(atr) and entree - stop < atr:
        alertes.append(
            f"Stop plus proche que l'amplitude moyenne d'une séance (ATR = {fmt.nombre(atr)}) : il risque "
            "d'être touché par le simple bruit du marché."
        )
    if r.limite_par == "capital":
        alertes.append("Position limitée par ton capital : tu risques moins que ton maximum autorisé.")
    elif r.limite_par == "ligne":
        alertes.append(
            f"Position plafonnée à {fmt.pct(position_max_pct, 0, False)} du capital pour ne pas tout miser "
            "sur une seule ligne."
        )
    return alertes


# --------------------------------------------------------------------------
# Espérance mathématique d'un système de trading
# --------------------------------------------------------------------------


def esperance_r(taux_reussite_pct: float, ratio_gain_risque: float, frais_r: float = 0.0) -> float:
    """Gain moyen par trade, exprimé en multiples du risque (R), frais déduits."""
    p = taux_reussite_pct / 100
    return p * ratio_gain_risque - (1 - p) - frais_r


def taux_reussite_minimal(ratio_gain_risque: float, frais_r: float = 0.0) -> float:
    """Pourcentage de trades gagnants nécessaire pour ne pas perdre d'argent."""
    return (1 + frais_r) / (ratio_gain_risque + 1) * 100
