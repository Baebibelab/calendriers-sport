import datetime as dt
import json
from pathlib import Path

import pytest

from calendriers import judo
from test_ics import relire

DONNEES = Path(__file__).parent / "donnees"
AUJOURDHUI = dt.date(2026, 12, 22)

# Calendrier 2027 relevé le 22 décembre 2026.
ATTENDUS_2027 = [
    ("02-05", "02-07", "Paris"),
    ("02-19", "02-21", "Baku"),
    ("03-05", "03-07", "Tashkent"),
    ("03-12", "03-14", "Linz"),
    ("03-26", "03-28", "Tbilisi"),
    ("04-15", "04-18", "Apeldoorn"),
    ("04-30", "05-02", "Dushanbe"),
    ("06-07", "06-13", "Astana"),
    ("06-14", "06-14", "Astana"),  # championnats du monde par équipes mixtes
    ("06-25", "06-27", "Ulaanbaatar"),
    ("07-02", "07-04", "Qingdao"),
    ("08-27", "08-29", "Lausanne"),
    ("09-17", "09-19", "Lima"),
    ("10-01", "10-03", "Budapest"),
    ("10-22", "10-24", "Abu Dhabi"),
    ("11-12", "11-14", "Zagreb"),
    ("12-04", "12-05", "Tokyo"),
]


def lire(nom):
    return json.loads((DONNEES / nom).read_text(encoding="utf-8"))


@pytest.fixture
def api(monkeypatch):
    """Remplace l'API par les réponses enregistrées, modifiables par chaque test."""
    reponses = {2026: lire("ijf-2026.json"), 2027: lire("ijf-2027.json")}
    monkeypatch.setattr(judo, "telecharger", lambda annee: reponses[annee])
    return reponses


def test_les_epreuves_attendues_en_2027(api):
    trouves = [e for e in judo.evenements(AUJOURDHUI) if e.debut.year == 2027]
    trouves.sort(key=lambda e: e.debut)
    assert [(e.debut.strftime("%m-%d"), e.fin.strftime("%m-%d"), e.lieu.split(",")[0])
            for e in trouves] == ATTENDUS_2027


def test_l_annee_en_cours_est_incluse(api):
    trouves = [e.titre for e in judo.evenements(AUJOURDHUI) if e.debut.year == 2026]
    assert len(trouves) == 18
    assert "🥋 Dushanbe World Judo Masters 2026" in trouves


def test_ne_waza_veterans_et_kata_ecartes(api):
    noms = [c["name"] for annee in api.values() for c in annee]
    assert "Ne-Waza European Judo Championships 2027" in noms
    assert any("Veterans" in n for n in noms) and any("Kata" in n for n in noms)
    for e in judo.evenements(AUJOURDHUI):
        assert not any(mot in e.titre.lower() for mot in ("ne-waza", "veteran", "kata"))


@pytest.mark.parametrize("nom, garde", [
    ("Olympic Games Paris 2024", True),
    ("Olympic Games Tokyo 2020", True),
    ("Olympic Games Paris 2024 Mixed Teams", False),
    ("Judo for children mixed team event", False),  # classé Grand Slam par l'IJF
    ("IJF Ordinary Congress 2021", False),          # classé World Championships par l'IJF
    ("Las Vegas World Championships Veterans 2024", False),
    ("Las Vegas World Championships Kata 2024", False),
])
def test_cas_particuliers(nom, garde):
    (competition,) = [c for c in lire("ijf-cas-particuliers.json") if c["name"] == nom]
    assert bool(judo.symbole(competition)) is garde


def test_contenu_d_un_evenement(api):
    (paris,) = [e for e in judo.evenements(AUJOURDHUI) if e.uid.startswith("ijf-3376@")]
    assert paris.titre == "🥋 Paris Grand Slam 2027"
    assert paris.lieu == "Paris, France"
    assert paris.url == "https://www.ijf.org/competition/3376"
    assert paris.modifie == dt.datetime.fromtimestamp(1796220760, dt.timezone.utc)


def test_une_date_modifiee_garde_le_meme_uid(api):
    avant = {e.uid for e in judo.evenements(AUJOURDHUI)}
    for c in api[2027]:
        c["date_from"] = c["date_to"] = "2027/12/31"
    assert {e.uid for e in judo.evenements(AUJOURDHUI)} == avant


def test_annee_suivante_pas_encore_publiee(api):
    api[2027] = []
    assert len(judo.evenements(AUJOURDHUI)) == 18


def test_annee_en_cours_vide_est_une_erreur(api):
    api[2026] = []
    with pytest.raises(ValueError):
        judo.evenements(AUJOURDHUI)


def test_fichier_relu_par_icalendar(api):
    from calendriers import ics
    calendrier, evenements = relire(ics.calendrier(judo.NOM, judo.evenements(AUJOURDHUI)))
    assert calendrier["X-WR-CALNAME"] == judo.NOM
    assert len(evenements) == 35
    assert len({e["UID"] for e in evenements}) == 35
    for e in evenements:
        assert e["SUMMARY"] and e["LOCATION"] and e["URL"].startswith("https://www.ijf.org/")
