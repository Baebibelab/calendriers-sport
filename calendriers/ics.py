"""Écriture du format iCalendar (RFC 5545), commune à tous les flux."""
import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True)
class Evenement:
    uid: str             # stable : fondé sur l'identifiant de la source
    titre: str
    debut: dt.date
    fin: dt.date         # dernier jour, inclus
    lieu: str
    description: str
    url: str
    modifie: dt.datetime  # en UTC ; ne doit jamais être l'heure de génération


def echapper(texte):
    texte = texte.replace("\r\n", "\n").replace("\r", "\n")
    return (texte.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def replier(ligne):
    """Coupe une ligne à 75 octets sans couper un caractère UTF-8."""
    morceaux, courant, taille = [], "", 0
    for caractere in ligne:
        octets = len(caractere.encode("utf-8"))
        if taille + octets > 75:
            morceaux.append(courant)
            courant, taille = "", 1  # l'espace qui ouvre la ligne suivante compte
        courant += caractere
        taille += octets
    return "\r\n ".join(morceaux + [courant])


def calendrier(nom, evenements):
    lignes = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//calendriers-sport//FR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:" + echapper(nom),
        "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
        "X-PUBLISHED-TTL:PT12H",
    ]
    for e in sorted(evenements, key=lambda e: (e.debut, e.titre, e.uid)):
        lendemain = max(e.debut, e.fin) + dt.timedelta(days=1)  # borne exclusive
        lignes += [
            "BEGIN:VEVENT",
            "UID:" + e.uid,
            "DTSTAMP:" + e.modifie.strftime("%Y%m%dT%H%M%SZ"),
            "DTSTART;VALUE=DATE:" + e.debut.strftime("%Y%m%d"),
            "DTEND;VALUE=DATE:" + lendemain.strftime("%Y%m%d"),
            "SUMMARY:" + echapper(e.titre),
            "LOCATION:" + echapper(e.lieu),
            "DESCRIPTION:" + echapper(e.description),
            "URL:" + e.url,
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lignes.append("END:VCALENDAR")
    return "\r\n".join(map(replier, lignes)) + "\r\n"
