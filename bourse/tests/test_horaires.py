"""Ouverture des places boursières, à l'heure de l'utilisateur."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from noyau import horaires


def _etat(instant, fuseau="America/Cayenne"):
    return {p["place"]: p for p in horaires.etat_places(instant, fuseau)}


def test_mercredi_apres_midi_a_paris_en_hiver():
    etat = _etat(datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc))
    assert etat["Trade Republic (LS Exchange)"]["horaires_locaux"] == "03:30 – 19:00"
    assert etat["Euronext Paris"]["horaires_locaux"] == "05:00 – 13:30"
    assert etat["Euronext Paris"]["statut"] == "Ouverte"
    assert etat["New York (NYSE, Nasdaq)"]["horaires_locaux"] == "11:30 – 18:00"
    assert etat["New York (NYSE, Nasdaq)"]["statut"] == "Ouverte"
    assert etat["Tokyo"]["statut"] == "Fermée"


def test_heure_d_ete_en_europe():
    etat = _etat(datetime(2026, 7, 15, 12, 0, tzinfo=timezone.utc))
    assert etat["Euronext Paris"]["horaires_locaux"] == "04:00 – 12:30"
    assert etat["New York (NYSE, Nasdaq)"]["horaires_locaux"] == "10:30 – 17:00"


def test_week_end_tout_est_ferme():
    etat = _etat(datetime(2026, 12, 19, 15, 0, tzinfo=timezone.utc))  # samedi
    assert all(p["statut"] == "Fermée" for p in etat.values())
    assert etat["Euronext Paris"]["prochain"].startswith("ouvre lun.")


def test_pause_de_midi_a_tokyo():
    etat = _etat(datetime(2026, 12, 16, 3, 0, tzinfo=timezone.utc))  # 12 h 00 à Tokyo
    assert etat["Tokyo"]["statut"] == "Fermée"
    assert "dans 30 min" in etat["Tokyo"]["prochain"]


def test_autre_fuseau():
    etat = _etat(datetime(2026, 12, 16, 15, 0, tzinfo=timezone.utc), "Europe/Paris")
    assert etat["Euronext Paris"]["horaires_locaux"] == "09:00 – 17:30"


def test_instant_sans_fuseau_refuse():
    with pytest.raises(ValueError):
        horaires.etat_places(datetime(2026, 12, 16, 15, 0))


@pytest.mark.parametrize(("delta", "texte"), [
    (timedelta(minutes=5), "5 min"), (timedelta(hours=2, minutes=7), "2 h 07"),
    (timedelta(days=1, hours=3), "1 j 3 h"), (timedelta(seconds=-30), "0 min"),
])
def test_duree(delta, texte):
    assert horaires.duree(delta) == texte
