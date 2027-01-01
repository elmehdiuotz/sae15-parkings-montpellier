# SAE 15 - Mini-projet : fonctions de lecture et de calcul, utilisées par page_web.py

import csv
import gzip
import math
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janv.", "févr.", "mars", "avril", "mai", "juin",
        "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def lire_liste(fichier):
    """Lit la liste des parkings (ou des stations) : {identifiant court: infos}."""
    lieux = {}
    with open(fichier, encoding="utf-8") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            lieux[ligne["id"].split(":")[-1]] = {
                "nom": ligne["nom"],
                "total": int(ligne["total"]),
                "position": (float(ligne["latitude"]), float(ligne["longitude"])),
                "type": ligne["type"],
            }
    return lieux


def heure_locale(texte):
    """Convertit '2026-01-01T00:00:00Z' (UTC) en heure de Montpellier."""
    return datetime.fromisoformat(texte.replace("Z", "+00:00")).astimezone(PARIS)


def lire_voitures(fichier, parkings):
    """Renvoie (mesures, rejets).
    mesures : {id: {heure: (taux moyen, taux max)}}, taux d'occupation en %.
    rejets  : liste des mesures impossibles (plus de places libres que de places)."""
    mesures, rejets = defaultdict(dict), []
    with gzip.open(fichier, "rt", encoding="utf-8") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            identifiant = ligne["id"]
            total = parkings[identifiant]["total"]
            libres_moy = float(ligne["availableSpotNumber_moy"])
            libres_min = float(ligne["availableSpotNumber_min"])
            libres_max = float(ligne["availableSpotNumber_max"])
            # tolérance de 10 % : quelques parkings dépassent un peu leur capacité officielle
            if libres_min < 0 or libres_max > total * 1.1:
                rejets.append((parkings[identifiant]["nom"], ligne["heure_utc"], libres_max, total))
                continue
            taux_moyen = max(0, 100 * (1 - libres_moy / total))
            taux_max = max(0, 100 * (1 - libres_min / total))
            mesures[identifiant][heure_locale(ligne["heure_utc"])] = (taux_moyen, taux_max)
    return mesures, rejets


def lire_velos(fichier):
    """Renvoie {id: {heure: (taux d'occupation, vélos, bornes libres)}}.
    Taux = vélos présents / (vélos présents + bornes libres).
    Avant le 9 avril 2026 l'API ne donne pas les bornes libres : on les calcule
    avec la capacité habituelle de la station (médiane de vélos + bornes libres)."""
    lignes = defaultdict(list)
    with gzip.open(fichier, "rt", encoding="utf-8") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            if ligne["availableBikeNumber_moy"] != "":
                libres = ligne["freeSlotNumber_moy"]
                lignes[ligne["id"]].append((heure_locale(ligne["heure_utc"]),
                                            float(ligne["availableBikeNumber_moy"]),
                                            None if libres == "" else float(libres)))
    mesures = defaultdict(dict)
    for station, serie in lignes.items():
        capacites = sorted(v + l for _, v, l in serie if l is not None)
        if not capacites:
            continue
        capacite = capacites[len(capacites) // 2]
        for heure, velos, libres in serie:
            if libres is None:
                libres = max(0, capacite - velos)
            if velos + libres > 0:
                mesures[station][heure] = (100 * velos / (velos + libres), velos, libres)
    return mesures

def moyenne(valeurs):
    valeurs = list(valeurs)
    return sum(valeurs) / len(valeurs) if valeurs else float("nan")


def ecart_type(valeurs):
    valeurs = list(valeurs)
    m = moyenne(valeurs)
    return math.sqrt(moyenne((v - m) ** 2 for v in valeurs))


def correlation(x, y):
    """Coefficient de corrélation : 1 = évoluent ensemble, 0 = aucun lien, -1 = en sens inverse."""
    mx, my = moyenne(x), moyenne(y)
    covariance = moyenne((a - mx) * (b - my) for a, b in zip(x, y))
    return covariance / (ecart_type(x) * ecart_type(y))


def moyenne_par(serie, cle):
    """Regroupe une série {heure: taux} selon cle(heure) et fait la moyenne de chaque groupe."""
    groupes = defaultdict(list)
    for heure, taux in serie.items():
        groupes[cle(heure)].append(taux)
    return {k: moyenne(v) for k, v in sorted(groupes.items())}


def distance(a, b):
    """Distance en mètres entre deux points (latitude, longitude)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    x = (lon2 - lon1) * math.cos((lat1 + lat2) / 2)
    return 6371000 * math.hypot(x, lat2 - lat1)


def ecarts_a_l_habitude(serie):
    """Enlève le rythme normal : pour chaque heure, taux - moyenne du même mois,
    du même type de jour (semaine/week-end) et de la même heure."""
    def cle(h):
        return h.month, h.weekday() >= 5, h.hour
    habitude = moyenne_par(serie, cle)
    return {h: t - habitude[cle(h)] for h, t in serie.items()}
