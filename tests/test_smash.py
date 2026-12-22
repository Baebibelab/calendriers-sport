import datetime as dt
import io
import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

import generer
from calendriers import ics, smash
from test_ics import relire

DONNEES = Path(__file__).parent / "donnees"
AUJOURDHUI = dt.date(2026, 12, 22)


def lire(nom):
    return json.loads((DONNEES / nom).read_text(encoding="utf-8"))


def horodatage(texte):
    return int(dt.datetime.fromisoformat(texte).timestamp())


def tournoi(nom="Tournoi", inscrits=10, debut="2027-02-13T10:00:00-08:00",
            fin="2027-02-13T22:00:00-08:00", en_ligne=False, **champs):
    base = {"id": 1, "name": nom, "slug": "tournament/x", "startAt": horodatage(debut),
            "endAt": horodatage(fin) if fin else None, "createdAt": 1790000000,
            "timezone": "America/Los_Angeles", "city": "Oakland", "addrState": "CA",
            "countryCode": "US",
            "events": [{"isOnline": en_ligne, "numEntrants": inscrits}]}
    return {**base, **champs}


# Extrait des réponses de start.gg du 22 décembre 2026.
ATTENDUS = [
    ("12-26", "12-26", "第75回スマバトSP"),
    ("01-08", "01-10", "Afterburner 2027"),
    ("01-16", "01-17", "マエスマ'TOP#3 / Maesuma'TOP#3"),
    ("01-22", "01-24", "Let's Make BIG Moves 2027: Championship Edition"),
    ("02-12", "02-14", "Genesis X4"),
    ("02-20", "02-21", "Avalon: Renaissance"),
    ("02-20", "02-21", "九龍withスマバトFINAL"),
    ("04-23", "04-25", "LVL UP EXPO 2027"),
    ("05-27", "05-30", "MomoCON 2027"),
    ("07-02", "07-04", "Get On My Level 2027 - Canadian Fighting Game Championships"),
]


def test_les_majors_attendus():
    trouves = [smash.evenement(t) for t in lire("startgg.json") if smash.garder(t)]
    trouves.sort(key=lambda e: (e.debut, e.titre))
    assert [(e.debut.strftime("%m-%d"), e.fin.strftime("%m-%d"), e.titre[2:])
            for e in trouves] == ATTENDUS


@pytest.mark.parametrize("mot", ["Saucismash", "La Tea Party", "Unit Smash", "Road to",
                                 "Genesis Arena", "Pre-Local", "Kagaribi 16 At Home"])
def test_hebdomadaires_et_tournois_en_ligne_ecartes(mot):
    concernes = [t for t in lire("startgg.json") if mot in t["name"]]
    assert concernes and not any(map(smash.garder, concernes))


def test_fichier_relu_par_icalendar():
    gardes = [smash.evenement(t) for t in lire("startgg.json") if smash.garder(t)]
    texte = ics.calendrier(smash.NOM, gardes)
    assert max(map(len, texte.encode("utf-8").split(b"\r\n"))) <= 75
    calendrier, relus = relire(texte)
    assert calendrier["X-WR-CALNAME"] == smash.NOM
    assert {str(e["SUMMARY"]) for e in relus} == {e.titre for e in gardes}
    for e in relus:
        assert e["LOCATION"] and e["URL"].startswith("https://www.start.gg/tournament/")


DEUX_JOURS = {"debut": "2027-02-13T10:00:00-08:00", "fin": "2027-02-14T22:00:00-08:00"}


@pytest.mark.parametrize("cas, garde", [
    (tournoi("Tournoi inconnu", 300), True),
    (tournoi("Tournoi inconnu", 299, **DEUX_JOURS), False),
    (tournoi("Official SSBU ALTS Tournament", 700, city=None, addrState=None), False),
    (tournoi("Genesis X5", 0, city=None, addrState=None, countryCode=None, **DEUX_JOURS), True),
    (tournoi("Genesis X4", 0, **DEUX_JOURS), True),
    (tournoi("Genesis X4", None, **DEUX_JOURS), True),
    (tournoi("The Colossel 2027", 0, **DEUX_JOURS), True),
    (tournoi("Let\u2019s Make BIG Moves 2027", 0, **DEUX_JOURS), True),
    (tournoi("Kagaribi 15", 150), True),
    (tournoi("Kagaribi 15", 149), False),
    (tournoi("Road to Genesis", 40, **DEUX_JOURS), False),
    (tournoi("Genesis X4", 900, en_ligne=True, **DEUX_JOURS), False),
    (tournoi("Sans événement", events=[]), False),
    (tournoi("Sans événement", events=None), False),
])
def test_filtre(cas, garde):
    assert smash.garder(cas) is garde


def test_un_petit_evenement_en_ligne_n_ecarte_pas_un_major():
    evenements = [{"isOnline": True, "numEntrants": 20}, {"isOnline": False, "numEntrants": 800}]
    assert smash.garder(tournoi("Major", events=evenements))


def test_un_gros_evenement_en_ligne_ne_fait_pas_un_major():
    evenements = [{"isOnline": True, "numEntrants": 800}, {"isOnline": False, "numEntrants": 20}]
    assert not smash.garder(tournoi("Tournoi", events=evenements))


@pytest.mark.parametrize("cas, attendu", [
    # Finit à 23 h 59 en Californie, soit le lendemain en UTC.
    (tournoi(debut="2027-02-12T09:00:00-08:00", fin="2027-02-14T23:59:00-08:00"), ("02-12", "02-14")),
    # Finit à minuit pile.
    (tournoi(debut="2027-02-12T09:00:00-08:00", fin="2027-02-15T00:00:00-08:00"), ("02-12", "02-14")),
    # Commence le matin au Japon, soit la veille en UTC.
    (tournoi(debut="2027-02-20T08:00:00+09:00", fin="2027-02-21T20:00:00+09:00",
             timezone="Asia/Tokyo"), ("02-20", "02-21")),
    # Fuseau absent ou inconnu : décalage selon le pays.
    (tournoi(debut="2027-02-20T08:00:00+09:00", fin="2027-02-21T20:00:00+09:00",
             timezone=None, countryCode="JP"), ("02-20", "02-21")),
    (tournoi(debut="2027-02-12T09:00:00-08:00", fin="2027-02-14T23:59:00-08:00",
             timezone="Nulle/Part"), ("02-12", "02-14")),
    # Date de fin absente ou mal saisie.
    (tournoi(debut="2027-02-12T09:00:00-08:00", fin=None), ("02-12", "02-12")),
    (tournoi(debut="2027-02-12T09:00:00-08:00", fin="2027-06-12T09:00:00-07:00"), ("02-12", "02-12")),
])
def test_jours_dans_le_fuseau_du_tournoi(cas, attendu):
    assert tuple(d.strftime("%m-%d") for d in smash.dates(cas)) == attendu


def test_major_annonce_sans_lieu():
    sans_lieu = tournoi("Genesis X5", city=None, addrState=None, countryCode=None)
    assert smash.evenement(sans_lieu).lieu == "Lieu à confirmer"


def test_le_nombre_d_inscrits_ne_change_pas_le_fichier():
    a, b = (ics.calendrier("x", [smash.evenement(tournoi("Genesis", n))]) for n in (300, 900))
    assert a == b


# --- Dialogue avec l'API, sans réseau ------------------------------------------


@pytest.fixture
def startgg(monkeypatch):
    """Faux start.gg : une liste de tournois, et des erreurs à renvoyer avant."""
    class Startgg:
        tournois, erreurs, complexite_max, appels = [], [], 1000, []

        def ouvrir(self, requete, timeout):
            v = json.loads(requete.data)["variables"]
            self.appels.append(v)
            if self.erreurs:
                code, corps = self.erreurs.pop(0)
                if code != 200:
                    raise urllib.error.HTTPError(requete.full_url, code, "", {}, io.BytesIO(corps))
                return io.BytesIO(corps)
            if v["parPage"] > self.complexite_max:
                return io.BytesIO(b'{"success": false, "message": "Query complexity too high."}')
            debut = (v["page"] - 1) * v["parPage"]
            pages = -(-len(self.tournois) // v["parPage"])
            return io.BytesIO(json.dumps({"data": {"tournaments": {
                "pageInfo": {"totalPages": pages},
                "nodes": self.tournois[debut:debut + v["parPage"]]}}}).encode())

    faux = Startgg()
    faux.erreurs, faux.appels = [], []
    monkeypatch.setattr(urllib.request, "urlopen", faux.ouvrir)
    monkeypatch.setattr(smash.time, "sleep", lambda secondes: None)
    monkeypatch.setenv("STARTGG_TOKEN", "jeton-de-test")
    return faux


def lancer(dossier):
    return generer.main(["smash"], AUJOURDHUI, dossier)


def test_toutes_les_pages_sont_lues(startgg):
    startgg.tournois = [tournoi(id=i, inscrits=300) for i in range(120)]
    assert len(smash.evenements(AUJOURDHUI)) == 120
    assert [v["page"] for v in startgg.appels] == [1, 2, 3]


def test_fenetre_de_30_jours_passes_a_400_futurs(startgg):
    startgg.tournois = [tournoi(inscrits=300)]
    smash.evenements(AUJOURDHUI)
    (v,) = startgg.appels
    assert v["debut"] == horodatage("2026-11-22T00:00:00+00:00")
    assert v["fin"] == horodatage("2028-01-26T00:00:00+00:00")


def test_pages_plus_petites_si_la_requete_est_trop_complexe(startgg):
    startgg.tournois = [tournoi(id=i, inscrits=300) for i in range(60)]
    startgg.complexite_max = 25
    assert len(smash.evenements(AUJOURDHUI)) == 60


def test_limite_de_debit_puis_succes(startgg):
    startgg.tournois = [tournoi(inscrits=300)]
    startgg.erreurs = [(429, b'{"success": false, "message": "Rate limit exceeded - api-token"}')]
    assert len(smash.evenements(AUJOURDHUI)) == 1


def test_jeton_refuse_sans_nouvel_essai(startgg, tmp_path, capsys):
    (tmp_path / "smash-ultimate.ics").write_bytes(b"ancien")
    startgg.erreurs = [(400, b'{"success": false, "message": "Invalid authentication token"}')]
    assert lancer(tmp_path) == 1
    assert len(startgg.appels) == 1
    assert (tmp_path / "smash-ultimate.ics").read_bytes() == b"ancien"
    messages = capsys.readouterr().err
    assert "refusé ou expiré" in messages and "jeton-de-test" not in messages


@pytest.mark.parametrize("corps", [
    b'{"data": {"tournaments": {"pageInfo": {"totalPages": 0}, "nodes": []}}}',
    b'{"data": {"tournaments": null}, "errors": [{"message": "oups"}]}',
    b'{"data": {"tournaments": {"pageInfo": {"totalPages": null}, "nodes": [{}]}}}',
    b"<html>maintenance</html>",
    b"[]",
])
def test_reponse_inutilisable_garde_l_ancien_fichier(startgg, tmp_path, corps):
    (tmp_path / "smash-ultimate.ics").write_bytes(b"ancien")
    startgg.erreurs = [(200, corps)] * 4
    assert lancer(tmp_path) == 1
    assert (tmp_path / "smash-ultimate.ics").read_bytes() == b"ancien"


def test_aucun_major_garde_l_ancien_fichier(startgg, tmp_path):
    (tmp_path / "smash-ultimate.ics").write_bytes(b"ancien")
    startgg.tournois = [tournoi("Hebdo", 12)]
    assert lancer(tmp_path) == 1
    assert (tmp_path / "smash-ultimate.ics").read_bytes() == b"ancien"


def test_deux_executions_identiques(startgg, tmp_path):
    startgg.tournois = [tournoi(id=i, inscrits=300) for i in range(3)]
    assert lancer(tmp_path) == 0
    premier = (tmp_path / "smash-ultimate.ics").read_bytes()
    (tmp_path / "smash-ultimate.ics").unlink()
    startgg.tournois.reverse()
    assert lancer(tmp_path) == 0
    assert (tmp_path / "smash-ultimate.ics").read_bytes() == premier
