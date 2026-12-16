"""Nombres à la française."""

from noyau import format as fmt

NBSP = " "


def test_nombres():
    assert fmt.nombre(1234.5) == f"1{NBSP}234,50"
    assert fmt.nombre(-0.5, 1, signe=True) == "-0,5"
    assert fmt.euros(1500, 0) == f"1{NBSP}500{NBSP}€"
    assert fmt.pct(3.21) == f"+3,2{NBSP}%"
    assert fmt.pct(3.21, signe=False) == f"3,2{NBSP}%"


def test_valeurs_manquantes():
    assert fmt.nombre(None) == "—"
    assert fmt.euros(float("nan")) == "—"
    assert fmt.pct(None) == "—"


def test_zero_sans_signe():
    assert fmt.pct(0.0) == f"0,0{NBSP}%"
    assert fmt.pct(-0.01) == f"0,0{NBSP}%"
    assert fmt.euros(0.004, signe=True) == f"0,00{NBSP}€"
    assert fmt.pct(0.06) == f"+0,1{NBSP}%"
