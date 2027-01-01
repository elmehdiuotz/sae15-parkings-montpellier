# SAE 15 - Mini-projet : fabrique la page web index.html
#
# 1. calcule les résultats avec les fonctions de outils.py
# 2. les place dans modele.html (textes, mise en forme et graphiques)
#
# Utilisation : python page_web.py   puis ouvrir index.html dans un navigateur

import json
import os
from collections import Counter

from outils import *

DOSSIER = os.path.dirname(os.path.abspath(__file__))


def chemin(nom):
    return os.path.join(DOSSIER, nom)


def en_journee(h):
    return 8 <= h.hour < 20


def arrondir(valeurs):
    return [round(v, 1) for v in valeurs]


def profil(serie, filtre):
    """Taux moyen pour chacune des 24 heures, sur les jours choisis."""
    m = moyenne_par({h: t for h, t in serie.items() if filtre(h)}, lambda h: h.hour)
    return arrondir(m[h] for h in range(24))


TYPES_DE_JOUR = {
    "semaine": lambda h: h.weekday() < 5,
    "samedi": lambda h: h.weekday() == 5,
    "dimanche": lambda h: h.weekday() == 6,
}

# ---------- voitures ----------
parkings = lire_liste(chemin("data/voitures_liste.csv"))
voitures, rejets = lire_voitures(chemin("data/voitures_heures.csv.gz"), parkings)
taux = {p: {h: v[0] for h, v in serie.items()} for p, serie in voitures.items()}
places = {p: parkings[p]["total"] for p in taux}

liste_parkings = []
for p, serie in taux.items():
    pleines = [h for h, t in serie.items() if t >= 95]
    liste_parkings.append({
        "nom": parkings[p]["nom"],
        "position": parkings[p]["position"],
        "type": parkings[p]["type"] or "Non précisé",
        "places": places[p],
        "moyenne": round(moyenne(serie.values()), 1),
        "sature": len(pleines),
        "jour_sature": JOURS[Counter(h.weekday() for h in pleines).most_common(1)[0][0]] if pleines else "",
        "mois": len({h.month for h in serie}),
        "profils": {nom: profil(serie, f) for nom, f in TYPES_DE_JOUR.items()},
    })
liste_parkings.sort(key=lambda p: -p["moyenne"])
ensemble = sum(moyenne(taux[p].values()) * places[p] for p in taux) / sum(places.values())

# pour comparer les jours et les mois : seulement les parkings mesurés les 12 mois
complets = [p for p in taux if len({h.month for h in taux[p]}) == 12]


def ville(cle, filtre):
    """Moyenne des parkings complets, chaque parking pesant selon son nombre de places."""
    total = sum(places[p] for p in complets)
    resultat = Counter()
    for p in complets:
        for k, v in moyenne_par({h: t for h, t in taux[p].items() if filtre(h)}, cle).items():
            resultat[k] += v * places[p] / total
    return arrondir(resultat[k] for k in sorted(resultat))


# ---------- vélos ----------
stations = lire_liste(chemin("data/velos_liste.csv"))
velos = lire_velos(chemin("data/velos_heures.csv.gz"))
taux_velo = {s: {h: v[0] for h, v in serie.items()} for s, serie in velos.items()}


def ville_velo(cle, filtre=lambda h: True):
    """Total des vélos / total des bornes."""
    presents, bornes = Counter(), Counter()
    for serie in velos.values():
        for h, (_, v, libres) in serie.items():
            if filtre(h):
                presents[cle(h)] += v
                bornes[cle(h)] += v + libres
    return arrondir(100 * presents[k] / bornes[k] for k in sorted(bornes))


capacite = {s: moyenne(v[1] + v[2] for v in serie.values()) for s, serie in velos.items()}
moyenne_velo = sum(moyenne(taux_velo[s].values()) * capacite[s] for s in velos) / sum(capacite.values())
arretees = [s for s in velos if (max(velos[s]).month, max(velos[s]).day) < (12, 25)]

liste_stations = [{
    "nom": stations[s]["nom"],
    "position": stations[s]["position"],
    "places": round(capacite[s]),
    "profils": {nom: profil(taux_velo[s], f) for nom, f in TYPES_DE_JOUR.items()},
} for s in velos]

# ---------- relais voiture / vélo ----------
ecarts_voiture = {p: ecarts_a_l_habitude(s) for p, s in taux.items()}
ecarts_velo = {s: ecarts_a_l_habitude(x) for s, x in taux_velo.items()}
couples, proches = [], []
for p in taux:
    du_parking = []
    for s in taux_velo:
        communes = [h for h in ecarts_voiture[p] if h in ecarts_velo[s] and en_journee(h)]
        if len(communes) >= 500:
            r = correlation([ecarts_voiture[p][h] for h in communes], [ecarts_velo[s][h] for h in communes])
            d = distance(parkings[p]["position"], stations[s]["position"])
            du_parking.append([round(d), round(r, 2), parkings[p]["nom"], stations[s]["nom"]])
    couples += du_parking
    if parkings[p]["type"] == "Parc relais":
        d, r, nom, station = min(du_parking)
        bornes = next(round(capacite[s]) for s in stations if stations[s]["nom"] == station)
        proches.append([nom, places[p], station, d, bornes])

donnees = {
    "parkings": liste_parkings,
    "stations": liste_stations,
    "ensemble": round(ensemble, 1),
    "heures": {nom: ville(lambda h: h.hour, f) for nom, f in TYPES_DE_JOUR.items()},
    "jours": ville(lambda h: h.weekday(), en_journee),
    "mois": ville(lambda h: h.month, en_journee),
    "velo_moyenne": round(moyenne_velo, 1),
    "velo_mois": ville_velo(lambda h: h.month),
    "velo_heures": {"semaine": ville_velo(lambda h: h.hour, lambda h: h.weekday() < 5),
                    "week-end": ville_velo(lambda h: h.hour, lambda h: h.weekday() >= 5)},
    "couples": couples,
    "relais": sorted(proches, key=lambda x: x[3]),
}

with open(chemin("modele.html"), encoding="utf-8") as f:
    page = f.read()
with open(chemin("index.html"), "w", encoding="utf-8", newline="\n") as f:
    f.write(page.replace("/*DONNEES*/null", json.dumps(donnees, ensure_ascii=False)))

print("index.html créé")
print("parkings :", donnees["ensemble"], "%  vélos :", donnees["velo_moyenne"], "%")
print("parkings mesurés 12 mois :", len(complets), "  stations :", len(velos), "  arrêtées :", len(arretees))
print("jours :", donnees["jours"])
print("mois :", donnees["mois"])
print("mois vélos :", donnees["velo_mois"])
print("corrélation moyenne à moins de 300 m :", round(moyenne(c[1] for c in couples if c[0] < 300), 2))
