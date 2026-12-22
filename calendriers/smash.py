"""Majors Super Smash Bros. Ultimate en présentiel.

Source : l'API GraphQL de start.gg. Le jeton est lu dans STARTGG_TOKEN.
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

from .ics import Evenement

# --- Filtres, à modifier ici -------------------------------------------------

# Un tournoi en présentiel est gardé dès qu'un de ses événements Ultimate atteint ce seuil,
# à condition d'indiquer une ville : sans elle, c'est un essai ou un faux tournoi.
MIN_INSCRITS = 300

# Les tournois dont le nom commence par une de ces séries sont gardés plus tôt, avant que les
# inscriptions montent, s'ils durent au moins deux jours ou atteignent MIN_INSCRITS_SERIE.
SERIES = [
    "Genesis", "Let's Make Big Moves", "Collision", "Battle of BC", "Get On My Level",
    "Supernova", "Riptide", "Port Priority", "Community Effort Orlando", "CEO 20", "MomoCon",
    "LVL UP EXPO", "Kagaribi", "Umebura SP", "Ultimate Fighting Arena", "ClashMania",
    "LastDose2Sel", "Theodasium", "King Con", "Colossel",
]
MIN_INSCRITS_SERIE = 150

# Fenêtre, en jours avant et après aujourd'hui.
JOURS_PASSES = 30
JOURS_FUTURS = 400

# -----------------------------------------------------------------------------

NOM = "Smash Ultimate - majors"
API = "https://api.start.gg/gql/alpha"
JEUX = [1386]  # Super Smash Bros. Ultimate
PAR_PAGE = 50
PAUSE = 0.8               # secondes entre deux pages : 80 requêtes par minute au maximum
ATTENTES = (10, 30, 60)   # secondes entre deux tentatives
REQUETE = """
query Tournois($page: Int!, $parPage: Int!, $debut: Timestamp!, $fin: Timestamp!, $jeux: [ID]!) {
  tournaments(query: {page: $page, perPage: $parPage, sortBy: "startAt asc",
                      filter: {videogameIds: $jeux, afterDate: $debut, beforeDate: $fin}}) {
    pageInfo { totalPages }
    nodes {
      id name slug startAt endAt createdAt timezone city addrState countryCode
      events(filter: {videogameId: $jeux}) { isOnline numEntrants }
    }
  }
}"""

DEBUT_SERIE = re.compile("(the )?(%s)" % "|".join(map(re.escape, SERIES)), re.I)
# Décalage horaire approximatif, quand un tournoi n'indique pas son fuseau.
DECALAGES = {"US": -8, "CA": -7, "MX": -6, "BR": -3, "CL": -3, "JP": 9, "KR": 9, "AU": 10}


class ErreurStartgg(Exception):
    pass


class JetonRefuse(ErreurStartgg):
    pass


class TropComplexe(ErreurStartgg):
    pass


def interroger(variables):
    """Une page de résultats."""
    requete = urllib.request.Request(
        API, json.dumps({"query": REQUETE, "variables": variables}).encode(),
        {"Authorization": "Bearer " + os.environ.get("STARTGG_TOKEN", "").strip(),
         "Content-Type": "application/json", "User-Agent": "calendriers-sport/1.0"})
    code = 200
    try:
        with urllib.request.urlopen(requete, timeout=60) as reponse:
            corps = reponse.read()
    except urllib.error.HTTPError as erreur:
        code, corps = erreur.code, erreur.read()
    try:
        contenu = json.loads(corps)
        page = contenu["data"]["tournaments"]
        if contenu.get("errors") or not page["nodes"] or not page["pageInfo"]["totalPages"]:
            raise ValueError("réponse incomplète")
        return page
    except (ValueError, KeyError, TypeError):
        message = "HTTP %d : %s" % (code, corps[:300].decode("utf-8", "replace"))
    if "complexity" in message.lower():
        raise TropComplexe(message)
    if code in (401, 403) or "authentication token" in message.lower():
        raise JetonRefuse("jeton start.gg refusé ou expiré, voir le README (%s)" % message)
    raise ErreurStartgg(message)


def page_avec_reprises(variables):
    for attente in (*ATTENTES, None):
        try:
            return interroger(variables)
        except (JetonRefuse, TropComplexe):
            raise  # réessayer à l'identique ne servirait à rien
        except (ErreurStartgg, OSError) as erreur:
            if attente is None:
                raise
            print("smash, page %d : nouvel essai dans %d s (%s)"
                  % (variables["page"], attente, erreur), file=sys.stderr)
            time.sleep(attente)


def telecharger(debut, fin):
    """Tous les tournois avec un événement Ultimate qui commencent dans la fenêtre."""
    if not os.environ.get("STARTGG_TOKEN", "").strip():
        raise JetonRefuse("la variable STARTGG_TOKEN est vide, voir le README")
    par_page, page, tournois = PAR_PAGE, 1, []
    while True:
        try:
            resultat = page_avec_reprises({"page": page, "parPage": par_page, "debut": debut,
                                           "fin": fin, "jeux": JEUX})
        except TropComplexe:
            if par_page <= 5:
                raise
            par_page, page, tournois = par_page // 2, 1, []  # pages plus petites, on recommence
            continue
        tournois += resultat["nodes"]
        if page >= resultat["pageInfo"]["totalPages"]:
            return tournois
        page += 1
        time.sleep(PAUSE)


def jour(horodatage, tournoi):
    """Le jour sur place, pas en UTC."""
    try:
        fuseau = ZoneInfo(tournoi["timezone"])
    except (TypeError, ValueError, KeyError, OSError):  # absent ou inconnu
        fuseau = dt.timezone(dt.timedelta(hours=DECALAGES.get(tournoi["countryCode"], 1)))
    return dt.datetime.fromtimestamp(horodatage, fuseau).date()


def dates(tournoi):
    debut = jour(tournoi["startAt"], tournoi)
    # Une seconde de moins : un tournoi qui finit à minuit pile ne déborde pas sur le lendemain.
    fin = max(debut, jour((tournoi["endAt"] or tournoi["startAt"] + 1) - 1, tournoi))
    # Au-delà de dix jours, la date de fin est mal saisie.
    return (debut, fin) if (fin - debut).days <= 9 else (debut, debut)


def garder(tournoi):
    # Le champ isOnline du tournoi est vrai dès qu'un seul de ses événements est en ligne :
    # on regarde donc chaque événement Ultimate.
    sur_place = [e["numEntrants"] or 0 for e in tournoi["events"] or [] if not e["isOnline"]]
    if not sur_place:
        return False
    inscrits = max(sur_place)
    if inscrits >= MIN_INSCRITS and tournoi["city"]:
        return True
    nom = tournoi["name"].strip().replace("\u2019", "'")
    debut, fin = dates(tournoi)
    return bool(DEBUT_SERIE.match(nom)) and (fin > debut or inscrits >= MIN_INSCRITS_SERIE)


def evenement(tournoi):
    debut, fin = dates(tournoi)
    url = "https://www.start.gg/" + tournoi["slug"]
    return Evenement(
        uid="startgg-%s@calendriers-sport" % tournoi["id"],
        titre="🎮 " + " ".join(tournoi["name"].split()),
        debut=debut,
        fin=fin,
        lieu=", ".join(tournoi[c] for c in ("city", "addrState", "countryCode") if tournoi[c])
        or "Lieu à confirmer",
        # Pas de nombre d'inscrits : il change tous les jours.
        description="Super Smash Bros. Ultimate\n" + url,
        url=url,
        modifie=dt.datetime.fromtimestamp(tournoi["createdAt"], dt.timezone.utc),
    )


def evenements(aujourdhui):
    minuit = int(dt.datetime(aujourdhui.year, aujourdhui.month, aujourdhui.day,
                             tzinfo=dt.timezone.utc).timestamp())
    tournois = telecharger(minuit - JOURS_PASSES * 86400, minuit + JOURS_FUTURS * 86400)
    return list({t["id"]: evenement(t) for t in tournois if garder(t)}.values())
