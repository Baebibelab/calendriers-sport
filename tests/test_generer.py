import datetime as dt
import io
import urllib.error
import urllib.request

import pytest

import generer
from calendriers import judo
from test_judo import DONNEES

AUJOURDHUI = dt.date(2026, 12, 22)


@pytest.fixture
def reseau(monkeypatch):
    """Remplace le réseau ; `reseau.corps` force une réponse, `reseau.pannes` compte les échecs à simuler."""
    class Reseau:
        corps, pannes, appels = None, 0, 0

        def ouvrir(self, requete, timeout):
            self.appels += 1
            if self.pannes:
                self.pannes -= 1
                raise urllib.error.URLError("panne simulée")
            if self.corps is not None:
                return io.BytesIO(self.corps)
            annee = "2026" if "[year]=2026" in requete.full_url else "2027"
            return io.BytesIO((DONNEES / ("ijf-%s.json" % annee)).read_bytes())

    faux = Reseau()
    monkeypatch.setattr(urllib.request, "urlopen", faux.ouvrir)
    monkeypatch.setattr(judo.time, "sleep", lambda secondes: None)
    return faux


def lancer(dossier, *noms):
    return generer.main(list(noms), AUJOURDHUI, dossier)


def test_deux_executions_identiques(reseau, tmp_path):
    fichier = tmp_path / "judo.ics"
    assert lancer(tmp_path, "judo") == 0
    premier = fichier.read_bytes()
    fichier.unlink()
    assert lancer(tmp_path, "judo") == 0
    assert fichier.read_bytes() == premier


def test_quelques_pannes_puis_succes(reseau, tmp_path):
    reseau.pannes = 3
    assert lancer(tmp_path, "judo") == 0
    assert (tmp_path / "judo.ics").exists()


@pytest.mark.parametrize("corps", [
    b"[]",
    b'{"status": -1, "error": "SQLSTATE[42000]"}',
    b"<html>maintenance</html>",
    b"",
    b'[{"champ": "inconnu"}]',
])
def test_reponse_inutilisable_garde_l_ancien_fichier(reseau, tmp_path, corps):
    (tmp_path / "judo.ics").write_bytes(b"ancien")
    reseau.corps = corps
    assert lancer(tmp_path, "judo") == 1
    assert [f.name for f in tmp_path.iterdir()] == ["judo.ics"]
    assert (tmp_path / "judo.ics").read_bytes() == b"ancien"


def test_api_injoignable_garde_l_ancien_fichier(reseau, tmp_path):
    (tmp_path / "judo.ics").write_bytes(b"ancien")
    reseau.pannes = 99
    assert lancer(tmp_path, "judo") == 1
    assert reseau.appels == 4
    assert (tmp_path / "judo.ics").read_bytes() == b"ancien"


def test_un_flux_en_panne_n_arrete_pas_les_autres(reseau, tmp_path, monkeypatch):
    class EnPanne:
        NOM = "En panne"

        @staticmethod
        def evenements(aujourdhui):
            raise RuntimeError("panne")

    monkeypatch.setattr(generer, "FLUX", {"panne": (EnPanne, "panne.ics"),
                                          "judo": (judo, "judo.ics")})
    assert lancer(tmp_path) == 1
    assert [f.name for f in tmp_path.iterdir()] == ["judo.ics"]


def test_flux_inconnu(tmp_path):
    assert lancer(tmp_path, "curling") == 2
