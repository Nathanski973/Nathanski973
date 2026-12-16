"""Horaires des places boursières, convertis à l'heure locale (Cayenne par défaut).

Les jours fériés ne sont pas pris en compte : vérifie le calendrier de la
place avant un jour particulier (Noël, 1er mai, jours fériés américains).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Place:
    nom: str
    fuseau: str
    ouverture: time
    fermeture: time
    pause: tuple[time, time] | None = None
    note: str = ""


PLACES: list[Place] = [
    Place("Trade Republic (LS Exchange)", "Europe/Berlin", time(7, 30), time(23, 0),
          note="Hors des séances officielles, les écarts achat-vente s'élargissent."),
    Place("Euronext Paris", "Europe/Paris", time(9, 0), time(17, 30), note="Actions et ETF français."),
    Place("Xetra (Francfort)", "Europe/Berlin", time(9, 0), time(17, 30), note="Actions allemandes, ETF."),
    Place("New York (NYSE, Nasdaq)", "America/New_York", time(9, 30), time(16, 0), note="Actions américaines."),
    Place("Tokyo", "Asia/Tokyo", time(9, 0), time(15, 30), pause=(time(11, 30), time(12, 30))),
]


def _ouverte(place: Place, instant: datetime) -> bool:
    local = instant.astimezone(ZoneInfo(place.fuseau))
    if local.weekday() >= 5:
        return False
    heure = local.timetz().replace(tzinfo=None)
    if not place.ouverture <= heure < place.fermeture:
        return False
    if place.pause and place.pause[0] <= heure < place.pause[1]:
        return False
    return True


def _seance(place: Place, jour: date) -> tuple[datetime, datetime]:
    zone = ZoneInfo(place.fuseau)
    return datetime.combine(jour, place.ouverture, zone), datetime.combine(jour, place.fermeture, zone)


def _prochaine_ouverture(place: Place, instant: datetime) -> datetime:
    local = instant.astimezone(ZoneInfo(place.fuseau))
    if place.pause:
        reprise = datetime.combine(local.date(), place.pause[1], ZoneInfo(place.fuseau))
        if local.weekday() < 5 and datetime.combine(local.date(), place.pause[0], ZoneInfo(place.fuseau)) <= local < reprise:
            return reprise
    for decalage in range(8):
        jour = local.date() + timedelta(days=decalage)
        if jour.weekday() >= 5:
            continue
        ouverture, _ = _seance(place, jour)
        if ouverture > local:
            return ouverture
    raise RuntimeError("Aucune ouverture trouvée dans les 8 prochains jours.")


def _prochaine_fermeture(place: Place, instant: datetime) -> datetime:
    local = instant.astimezone(ZoneInfo(place.fuseau))
    if place.pause:
        debut_pause = datetime.combine(local.date(), place.pause[0], ZoneInfo(place.fuseau))
        if local < debut_pause:
            return debut_pause
    return _seance(place, local.date())[1]


def duree(delta: timedelta) -> str:
    minutes = max(int(delta.total_seconds() // 60), 0)
    jours, reste = divmod(minutes, 24 * 60)
    heures, minutes = divmod(reste, 60)
    if jours:
        return f"{jours} j {heures} h"
    if heures:
        return f"{heures} h {minutes:02d}"
    return f"{minutes} min"


def etat_places(instant: datetime, fuseau_local: str = "America/Cayenne") -> list[dict[str, str]]:
    """Pour chaque place : ouverte ou non, horaires du jour en heure locale, prochain changement."""
    if instant.tzinfo is None:
        raise ValueError("L'instant doit comporter un fuseau horaire.")
    zone_locale = ZoneInfo(fuseau_local)
    resultats = []
    for place in PLACES:
        jour_place = instant.astimezone(ZoneInfo(place.fuseau)).date()
        ouverture, fermeture = _seance(place, jour_place)
        ouverte = _ouverte(place, instant)
        if ouverte:
            prochain = _prochaine_fermeture(place, instant)
            evenement = f"ferme dans {duree(prochain - instant)}"
        else:
            prochain = _prochaine_ouverture(place, instant)
            jour = prochain.astimezone(zone_locale)
            quand = jour.strftime("%H:%M")
            if jour.date() != instant.astimezone(zone_locale).date():
                quand = f"{['lun', 'mar', 'mer', 'jeu', 'ven', 'sam', 'dim'][jour.weekday()]}. {quand}"
            evenement = f"ouvre {quand} (dans {duree(prochain - instant)})"
        resultats.append({
            "place": place.nom,
            "statut": "Ouverte" if ouverte else "Fermée",
            "horaires_locaux": f"{ouverture.astimezone(zone_locale):%H:%M} – {fermeture.astimezone(zone_locale):%H:%M}",
            "prochain": evenement,
            "note": place.note,
        })
    return resultats
