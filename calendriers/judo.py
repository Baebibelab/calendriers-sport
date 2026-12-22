"""Grands tournois seniors du judo mondial.

Source : l'API publique de l'IJF, sans jeton.
"""
import datetime as dt
import json
import re
import sys
import time
import urllib.request

from .ics import Evenement

# --- Filtres, à modifier ici -------------------------------------------------

# Niveaux gardés, tels que l'IJF les nomme, avec le symbole placé devant le titre.
# Autre niveau possible : "European Open".
NIVEAUX = {
    "Grand Slam": "🥋",
    "Grand Prix": "🥋",
    "Masters": "🥋",
    "World Championships": "🌍",
    "European Championships": "🇪🇺",
    "Olympic Games": "🏅",
}
# Même chose pour les épreuves par équipes.
# Autres niveaux possibles : "Olympic Games Mixed Teams", "Mixed Team Championships".
NIVEAUX_EQUIPES = {
    "Mixed Teams World Championships": "🌍",
}
# Noms écartés même si leur niveau est gardé.
EXCLUS = re.compile(r"cadet|junior|u23|veteran|kata|ne-?waza|adapted|deaf|uniformed"
                    r"|police|military|congress", re.I)

# -----------------------------------------------------------------------------

NOM = "Judo - grands tournois"
# with_teams=1 ajoute les épreuves par équipes, absentes de la liste sinon.
API = ("https://data.ijf.org/api/get_json?params[action]=competition.get_list"
       "&params[year]={annee}&params[id_age]=SEN&params[with_teams]=1")
ATTENTES = (10, 30, 60)  # secondes entre deux tentatives


def telecharger(annee):
    requete = urllib.request.Request(API.format(annee=annee),
                                     headers={"User-Agent": "calendriers-sport/1.0"})
    for attente in (*ATTENTES, None):
        try:
            with urllib.request.urlopen(requete, timeout=60) as reponse:
                donnees = json.load(reponse)
            if not isinstance(donnees, list):
                raise ValueError("réponse inattendue de l'IJF : %s" % str(donnees)[:200])
            return donnees
        except (OSError, ValueError) as erreur:
            if attente is None:
                raise
            print("judo %d : nouvel essai dans %d s (%s)" % (annee, attente, erreur),
                  file=sys.stderr)
            time.sleep(attente)


def symbole(competition):
    """Le symbole de la compétition si on la garde, sinon None."""
    if EXCLUS.search(competition["name"]) or "sen" not in competition["ages"]:
        return None
    par_equipes = str(competition["is_teams"]) == "1"
    return (NIVEAUX_EQUIPES if par_equipes else NIVEAUX).get(competition["rank_name"])


def jour(texte):
    return dt.datetime.strptime(texte, "%Y/%m/%d").date()


def evenement(competition):
    url = "https://www.ijf.org/competition/%s" % competition["id_competition"]
    return Evenement(
        uid="ijf-%s@calendriers-sport" % competition["id_competition"],
        titre="%s %s" % (symbole(competition), " ".join(competition["name"].split())),
        debut=jour(competition["date_from"]),
        fin=jour(competition["date_to"]),
        lieu=", ".join(x for x in (competition["city"], competition["country"]) if x),
        description="%s\n%s" % (competition["rank_name"], url),
        url=url,
        modifie=dt.datetime.fromtimestamp(int(competition["updated_at_ts"]), dt.timezone.utc),
    )


def evenements(aujourdhui):
    """Les événements de l'année en cours et de la suivante."""
    retenus = {}
    for annee in (aujourdhui.year, aujourdhui.year + 1):
        gardees = [c for c in telecharger(annee) if symbole(c)]
        # L'année suivante peut être vide tant que l'IJF ne l'a pas publiée, pas celle en cours.
        if not gardees and annee == aujourdhui.year:
            raise ValueError("aucune compétition retenue pour %d" % annee)
        retenus.update((c["id_competition"], evenement(c)) for c in gardees)
    return list(retenus.values())
