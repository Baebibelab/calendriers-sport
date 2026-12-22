# Calendriers sport

Des calendriers `.ics` auxquels s'abonner depuis un iPhone ou un Mac. GitHub Actions les met à jour chaque nuit.

| Calendrier | Contenu | Lien d'abonnement |
|---|---|---|
| Judo | Grand Slams, Grands Prix, Masters, championnats d'Europe et du monde, Jeux olympiques (seniors) | `https://raw.githubusercontent.com/Baebibelab/calendriers-sport/main/judo.ics` |

## S'abonner

**Sur iPhone** : Calendrier → Calendriers → Ajouter un calendrier → Ajouter un calendrier avec abonnement, puis coller le lien.

**Sur Mac** : Calendrier → Fichier → Nouvel abonnement à un calendrier, puis coller le lien. En choisissant l'emplacement iCloud, l'abonnement apparaît aussi sur l'iPhone.

## Changer les filtres

Les réglages sont en haut de `calendriers/judo.py` : niveaux gardés (`NIVEAUX`, `NIVEAUX_EQUIPES`) et noms écartés (`EXCLUS`). Une fois la modification poussée sur `main`, le calendrier se régénère tout seul.

L'année en cours et la suivante sont calculées à chaque exécution : rien à changer d'une saison à l'autre.

## Lancer à la main

```bash
python3 generer.py        # tous les flux
python3 generer.py judo   # un seul
```

Python 3 suffit, sans rien installer. Si une source est en panne, l'ancien fichier est conservé. Sur Mac, en cas d'erreur `CERTIFICATE_VERIFY_FAILED`, placer `SSL_CERT_FILE=/etc/ssl/cert.pem` devant la commande.

Les tests n'appellent pas le réseau :

```bash
uv run --with pytest --with icalendar pytest
```

## Bon à savoir

- Les championnats du monde par équipes mixtes n'apparaissent dans l'API de l'IJF qu'avec le paramètre `with_teams=1`, non documenté.
- `derniere-verification.txt` change une fois par mois, pour que GitHub ne suspende pas la mise à jour automatique après 60 jours sans activité.

## Sources

Projet personnel, sans lien officiel avec les organisateurs. Les données viennent de l'[IJF](https://www.ijf.org). Le calendrier de judo s'inspire de [lancew/ijf_ical](https://github.com/lancew/ijf_ical).
