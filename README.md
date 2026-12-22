# Calendriers sport

Des calendriers `.ics` auxquels s'abonner depuis un iPhone ou un Mac. GitHub Actions les met à jour chaque nuit.

| Calendrier | Contenu | Lien d'abonnement |
|---|---|---|
| Judo | Grand Slams, Grands Prix, Masters, championnats d'Europe et du monde, Jeux olympiques (seniors) | `https://raw.githubusercontent.com/Baebibelab/calendriers-sport/main/judo.ics` |
| Smash Ultimate | Majors en présentiel : 300 inscrits ou plus, et les grandes séries dès leur annonce | `https://raw.githubusercontent.com/Baebibelab/calendriers-sport/main/smash-ultimate.ics` |
| Rocket League | Majors et mondiaux RLCS, Esports World Cup | `https://raw.githubusercontent.com/Baebibelab/calendriers-sport/main/rocket-league.ics` |

## S'abonner

**Sur iPhone** : Calendrier → Calendriers → Ajouter un calendrier → Ajouter un calendrier avec abonnement, puis coller le lien.

**Sur Mac** : Calendrier → Fichier → Nouvel abonnement à un calendrier, puis coller le lien. En choisissant l'emplacement iCloud, l'abonnement apparaît aussi sur l'iPhone.

## Changer les filtres

Les réglages sont en haut de chaque fichier :

- `calendriers/judo.py` : niveaux gardés (`NIVEAUX`, `NIVEAUX_EQUIPES`) et noms écartés (`EXCLUS`) ;
- `calendriers/smash.py` : nombre d'inscrits (`MIN_INSCRITS`), grandes séries (`SERIES`) et fenêtre de dates ;
- `calendriers/rocket_league.py` : noms écartés (`EXCLUS`) et durée de conservation des tournois passés.

Une fois la modification poussée sur `main`, les calendriers se régénèrent tout seuls.

Les années sont calculées à chaque exécution : rien à changer d'une saison à l'autre.

## Renouveler le jeton start.gg, une fois par an

Le calendrier Smash a besoin d'un jeton, qui expire au bout d'un an. Quand il expire, GitHub envoie un mail d'échec et l'ancien calendrier reste en ligne ; les autres continuent de se mettre à jour.

1. Créer un jeton sur <https://start.gg/admin/profile/developer>.
2. L'enregistrer, en le collant quand la commande le demande :

   ```bash
   gh secret set STARTGG_TOKEN -R Baebibelab/calendriers-sport
   ```

3. Relancer la mise à jour :

   ```bash
   gh workflow run maj.yml -R Baebibelab/calendriers-sport
   ```

## Lancer à la main

```bash
python3 generer.py        # tous les flux
python3 generer.py judo   # un seul : judo, smash ou rocket-league
```

Python 3.9 ou plus récent suffit, sans rien installer. Le flux Smash lit le jeton dans la variable d'environnement `STARTGG_TOKEN`. Si une source est en panne, l'ancien fichier est conservé. Sur Mac, en cas d'erreur `CERTIFICATE_VERIFY_FAILED`, placer `SSL_CERT_FILE=/etc/ssl/cert.pem` devant la commande.

Les tests n'appellent pas le réseau :

```bash
uv run --with pytest --with icalendar pytest
```

## Bon à savoir

- Les championnats du monde par équipes mixtes n'apparaissent dans l'API de l'IJF qu'avec le paramètre `with_teams=1`, non documenté.
- Rocket League : seuls les tournois suivis par BLAST, l'organisateur des RLCS, sont pris en compte. Son API est publique mais non documentée. Le calendrier garde un an de tournois passés, pour ne pas être vide pendant les longues pauses.
- `derniere-verification.txt` change une fois par mois, pour que GitHub ne suspende pas la mise à jour automatique après 60 jours sans activité.

## Sources

Projet personnel, sans lien officiel avec les organisateurs. Les données viennent de l'[IJF](https://www.ijf.org), de [start.gg](https://www.start.gg) et de [BLAST](https://rocketleague.blast.tv). Le calendrier de judo s'inspire de [lancew/ijf_ical](https://github.com/lancew/ijf_ical).
