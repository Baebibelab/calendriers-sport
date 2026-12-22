import datetime as dt
import io
import json
import urllib.request
from pathlib import Path

import pytest

import generer
from calendriers import ics, rocket_league
from test_ics import relire

DONNEES = Path(__file__).parent / "donnees"
AUJOURDHUI = dt.date(2026, 12, 22)

# Relevé le 22 décembre 2026.
ATTENDUS = [
    ("02-19", "02-22", "RLCS Boston Major 1 2026"),
    ("05-20", "05-24", "RLCS Paris Major 2026"),
    ("08-12", "08-16", "Esports World Cup 2026"),
    ("09-15", "09-20", "RLCS World Championship 2026"),
    ("12-09", "12-13", "RLCS Club Championship Kick-Off 2027"),
]


def tournoi(**champs):
    return {"id": "x", "name": "RLCS Major", "startDate": "2027-03-18T12:00:00.000Z",
            "endDate": "2027-03-21T12:00:00.000Z", "location": "Boston, USA", "region": "",
            "createdAt": "2026-10-12T13:19:50.378Z", "deletedAt": None, **champs}


@pytest.fixture
def blast(monkeypatch):
    """Faux BLAST : `blast["corps"]` est la réponse renvoyée."""
    reponse = {"corps": (DONNEES / "blast.json").read_bytes()}
    monkeypatch.setattr(urllib.request, "urlopen",
                        lambda requete, timeout: io.BytesIO(reponse["corps"]))
    monkeypatch.setattr(rocket_league.time, "sleep", lambda secondes: None)
    return reponse


def test_les_tournois_attendus(blast):
    trouves = sorted(rocket_league.evenements(AUJOURDHUI), key=lambda e: e.debut)
    assert [(e.debut.strftime("%m-%d"), e.fin.strftime("%m-%d"), e.titre[2:])
            for e in trouves] == ATTENDUS


@pytest.mark.parametrize("cas, garde", [
    (tournoi(), True),
    (tournoi(location=None), True),
    (tournoi(location="Online"), False),
    (tournoi(region="EU"), False),
    (tournoi(region="EU", location=None), False),
    (tournoi(name="Esports World Cup 2027 LCQ"), False),
    (tournoi(deletedAt="2027-01-01T00:00:00.000Z"), False),
])
def test_filtre(cas, garde):
    assert rocket_league.garder(cas) is garde


@pytest.mark.parametrize("fin, attendu", [
    ("2027-03-21T12:00:00.000Z", 21),  # heure par défaut
    ("2027-03-21T22:30:00.000Z", 21),  # soirée en Europe
    ("2027-03-22T03:30:00.000Z", 21),  # soirée aux États-Unis
    ("2027-03-01T12:00:00.000Z", 18),  # fin mal saisie, avant le début
])
def test_dernier_jour(fin, attendu):
    assert rocket_league.dates(tournoi(endDate=fin))[1] == dt.date(2027, 3, attendu)


def test_le_calendrier_garde_un_an_de_tournois_passes(blast):
    # Même sans nouvelle annonce pendant la pause de 2027, il reste des événements.
    assert len(rocket_league.evenements(dt.date(2027, 8, 1))) == 3


def test_lieu_pas_encore_annonce():
    assert rocket_league.evenement(tournoi(location=None)).lieu == "Lieu à confirmer"


def test_fichier_relu_et_identique_sur_deux_executions(blast, tmp_path):
    fichier = tmp_path / "rocket-league.ics"
    contenus = []
    for _ in range(2):
        assert generer.main(["rocket-league"], AUJOURDHUI, tmp_path) == 0
        contenus.append(fichier.read_bytes())
        fichier.unlink()
    assert contenus[0] == contenus[1]
    calendrier, evenements = relire(contenus[0].decode("utf-8"))
    assert calendrier["X-WR-CALNAME"] == rocket_league.NOM
    assert len(evenements) == len(ATTENDUS)
    for e in evenements:
        assert e["LOCATION"] and e["URL"].startswith("https://rocketleague.blast.tv/tournaments/")


@pytest.mark.parametrize("corps", [b"[]", b'{"message": "Forbidden"}', b"<html>", b'[{"id": 1}]'])
def test_reponse_inutilisable_garde_l_ancien_fichier(blast, tmp_path, corps):
    (tmp_path / "rocket-league.ics").write_bytes(b"ancien")
    blast["corps"] = corps
    assert generer.main(["rocket-league"], AUJOURDHUI, tmp_path) == 1
    assert (tmp_path / "rocket-league.ics").read_bytes() == b"ancien"
