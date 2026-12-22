"""Grands tournois Rocket League : majors et mondiaux RLCS, Esports World Cup.

Source : l'API de BLAST, qui organise les RLCS. Elle est publique et sans jeton,
mais non documentée.
"""
import datetime as dt
import json
import re
import sys
import time
import urllib.request

from .ics import Evenement

# --- Filtres, à modifier ici -------------------------------------------------

# Seuls les tournois internationaux en présentiel sont gardés. Parmi eux, noms écartés :
EXCLUS = re.compile(r"\blcq\b|last chance|qualifier|showmatch", re.I)

# Tournois passés gardés dans le calendrier, en jours. Un an, car il peut s'écouler plusieurs
# mois sans grand tournoi et le calendrier ne doit jamais être vide.
JOURS_PASSES = 365

# -----------------------------------------------------------------------------

NOM = "Rocket League - grands tournois"
API = "https://api.blast.tv/v2/tournaments?game=rl"
ATTENTES = (10, 30, 60)  # secondes entre deux tentatives


def telecharger():
    requete = urllib.request.Request(API, headers={"User-Agent": "calendriers-sport/1.0"})
    for attente in (*ATTENTES, None):
        try:
            with urllib.request.urlopen(requete, timeout=60) as reponse:
                donnees = json.load(reponse)
            if not isinstance(donnees, list):
                raise ValueError("réponse inattendue de BLAST : %s" % str(donnees)[:200])
            return donnees
        except (OSError, ValueError) as erreur:
            if attente is None:
                raise
            print("rocket-league : nouvel essai dans %d s (%s)" % (attente, erreur),
                  file=sys.stderr)
            time.sleep(attente)


def instant(texte):
    return dt.datetime.strptime(texte[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)


def dates(tournoi):
    debut = instant(tournoi["startDate"]).date()
    # Les heures sont en UTC, sans fuseau : une finale américaine en soirée finit le lendemain
    # en UTC. Six heures de moins la ramènent au bon jour.
    fin = (instant(tournoi["endDate"]) - dt.timedelta(hours=6)).date()
    return debut, max(debut, fin)


def garder(tournoi):
    # Les qualifications régionales ont une région, les tournois internationaux n'en ont pas.
    international = not tournoi["region"]
    en_ligne = "online" in (tournoi["location"] or "").lower()
    return (international and not en_ligne and not tournoi["deletedAt"]
            and not EXCLUS.search(tournoi["name"]))


def evenement(tournoi):
    debut, fin = dates(tournoi)
    url = "https://rocketleague.blast.tv/tournaments/" + tournoi["id"]
    return Evenement(
        uid="blast-%s@calendriers-sport" % tournoi["id"],
        titre="🚀 " + " ".join(tournoi["name"].split()),
        debut=debut,
        fin=fin,
        lieu=tournoi["location"] or "Lieu à confirmer",
        description="Rocket League\n" + url,
        url=url,
        modifie=instant(tournoi["createdAt"]),
    )


def evenements(aujourdhui):
    limite = aujourdhui - dt.timedelta(days=JOURS_PASSES)
    gardes = {t["id"]: evenement(t) for t in telecharger() if garder(t)}
    return [e for e in gardes.values() if e.fin >= limite]
