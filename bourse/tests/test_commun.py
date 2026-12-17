"""Aides d'affichage partagées par les pages."""

import pytest

from vues import commun


def test_une_serie_garde_sa_couleur_quand_une_autre_disparait():
    memoire: dict[str, int] = {}
    avant = commun.couleurs_stables(["CAC 40", "S&P 500", "DAX"], memoire)
    apres = commun.couleurs_stables(["S&P 500", "DAX"], memoire)
    assert apres == {"S&P 500": avant["S&P 500"], "DAX": avant["DAX"]}
    # Une nouvelle série reprend la première couleur libérée, sans doublon.
    ajout = commun.couleurs_stables(["S&P 500", "DAX", "Or"], memoire)
    assert ajout["Or"] == avant["CAC 40"]
    assert len(set(ajout.values())) == 3


def test_la_palette_n_est_jamais_recyclee():
    with pytest.raises(ValueError):
        commun.couleurs_stables([f"série {i}" for i in range(len(commun.palette()) + 1)], {})


def test_zero_affiche_reste_neutre():
    assert commun.style_variation(-0.01) == ""
    assert commun.style_variation(0.0) == ""
    assert commun.style_variation(float("nan")) == ""
    assert commun.style_variation(0.06).startswith("color:")
    assert commun.style_variation(-0.06).startswith("color:")
