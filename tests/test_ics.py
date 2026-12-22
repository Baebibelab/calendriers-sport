import datetime as dt

import icalendar

from calendriers import ics


def evenement(**champs):
    base = dict(uid="1@test", titre="Titre", debut=dt.date(2027, 2, 5), fin=dt.date(2027, 2, 7),
                lieu="Paris, France", description="Ligne 1\nLigne 2", url="https://exemple.org/1",
                modifie=dt.datetime(2026, 12, 2, 14, 12, 40, tzinfo=dt.timezone.utc))
    return ics.Evenement(**{**base, **champs})


def relire(texte):
    calendrier = icalendar.Calendar.from_ical(texte.encode("utf-8"))
    evenements = calendrier.walk("VEVENT")
    assert not calendrier.errors and not any(e.errors for e in evenements)
    return calendrier, evenements


def test_journee_entiere_avec_fin_exclusive():
    texte = ics.calendrier("Test", [evenement()])
    assert "\r\nDTSTART;VALUE=DATE:20270205\r\n" in texte
    assert "\r\nDTEND;VALUE=DATE:20270208\r\n" in texte


def test_un_seul_jour_en_fin_de_mois():
    jour = dt.date(2027, 5, 31)
    assert "DTEND;VALUE=DATE:20270601" in ics.calendrier("Test", [evenement(debut=jour, fin=jour)])


def test_entete_et_transparence():
    texte = ics.calendrier("Mon calendrier", [evenement()])
    for ligne in ("X-WR-CALNAME:Mon calendrier", "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
                  "X-PUBLISHED-TTL:PT12H", "TRANSP:TRANSPARENT", "DTSTAMP:20261202T141240Z"):
        assert "\r\n%s\r\n" % ligne in texte


def test_echappement_relu_a_l_identique():
    titre = "Barre \\ point-virgule ; virgule , fin"
    texte = ics.calendrier("Test", [evenement(titre=titre)])
    assert "SUMMARY:Barre \\\\ point-virgule \\; virgule \\, fin" in texte
    _, (relu,) = relire(texte)
    assert relu["SUMMARY"] == titre
    assert relu["LOCATION"] == "Paris, France"
    assert relu["DESCRIPTION"] == "Ligne 1\nLigne 2"


def test_repli_a_75_octets_avec_japonais_et_emojis():
    titre = "🥋 スマブラ大会、東京グランドスラム 🇯🇵🏅 " * 8
    texte = ics.calendrier("Test", [evenement(titre=titre)])
    lignes = texte.encode("utf-8").split(b"\r\n")
    assert max(map(len, lignes)) <= 75
    assert any(ligne.startswith(b" ") for ligne in lignes)
    for ligne in lignes:
        ligne.decode("utf-8")  # échoue si un caractère a été coupé
    _, (relu,) = relire(texte)
    assert relu["SUMMARY"] == titre


def test_fins_de_ligne_crlf_partout():
    texte = ics.calendrier("Test", [evenement()])
    assert texte.endswith("END:VCALENDAR\r\n")
    assert "\n" not in texte.replace("\r\n", "")


def test_ordre_independant_de_la_source():
    a, b = evenement(uid="a@test"), evenement(uid="b@test", debut=dt.date(2027, 1, 1))
    assert ics.calendrier("Test", [a, b]) == ics.calendrier("Test", [b, a])
