"""Génère les calendriers : python generer.py [judo|smash|rocket-league]

Sans argument, tous les flux sont générés. Un flux en échec garde son ancien
fichier et n'empêche pas les autres ; le code de sortie vaut alors 1.
"""
import datetime as dt
import os
import sys
from pathlib import Path

from calendriers import ics, judo, rocket_league, smash

RACINE = Path(__file__).resolve().parent
FLUX = {
    "judo": (judo, "judo.ics"),
    "smash": (smash, "smash-ultimate.ics"),
    "rocket-league": (rocket_league, "rocket-league.ics"),
}


def generer(source, fichier, aujourdhui):
    evenements = source.evenements(aujourdhui)
    if not evenements:
        raise ValueError("aucun événement retenu")
    contenu = ics.calendrier(source.NOM, evenements).encode("utf-8")
    if fichier.exists() and fichier.read_bytes() == contenu:
        return "%d événements, inchangé" % len(evenements)
    # Écriture à côté puis remplacement : jamais de fichier à moitié écrit.
    provisoire = fichier.with_suffix(".tmp")
    provisoire.write_bytes(contenu)
    os.replace(provisoire, fichier)
    return "%d événements, mis à jour" % len(evenements)


def main(noms, aujourdhui=None, dossier=RACINE):
    inconnus = [n for n in noms if n not in FLUX]
    if inconnus:
        print("Flux inconnu : %s. Choix : %s" % (", ".join(inconnus), ", ".join(FLUX)),
              file=sys.stderr)
        return 2
    echecs = 0
    for nom in noms or FLUX:
        source, fichier = FLUX[nom]
        try:
            bilan = generer(source, Path(dossier) / fichier, aujourdhui or dt.date.today())
            print("%s : %s" % (nom, bilan))
        except Exception as erreur:  # un flux en panne ne doit pas arrêter les autres
            echecs += 1
            print("%s : ÉCHEC, ancien fichier conservé (%s: %s)"
                  % (nom, type(erreur).__name__, erreur), file=sys.stderr)
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
