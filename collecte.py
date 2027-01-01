# SAE 15 - Mini-projet : collecte de l'historique des parkings de Montpellier
#
# L'API garde l'historique des mesures. On demande pour chaque heure la moyenne,
# le minimum, le maximum et le nombre de mesures (agrégation faite par le serveur).
# On découpe par mois : une année entière d'un coup fait échouer le serveur.
#
# Chaque réponse est gardée dans data/brut/. Si le programme est interrompu,
# il suffit de le relancer : il reprend là où il s'est arrêté.
#
# Les heures sont en UTC (heure de Montpellier = UTC+1 en hiver, UTC+2 en été).

import csv
import gzip
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests

API = "https://portail-api-data.montpellier.fr/ngsi-ld/v1"
DEBUT = "2026-01-01"
FIN = "2026-12-31"      # jour exclu
NB_REQUETES = 3         # requêtes en parallèle (pas plus, pour ne pas surcharger l'API)

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
BRUT = os.path.join(DOSSIER, "brut")

# type d'entité -> (nom du fichier, attributs à récupérer)
SOURCES = {
    "OffStreetParking": ("voitures", ["availableSpotNumber"]),
    "BikeHireDockingStation": ("velos", ["availableBikeNumber", "freeSlotNumber"]),
}


def decouper_en_mois(debut, fin):
    """Renvoie la liste des périodes (début, fin) mois par mois."""
    periodes = []
    while debut < fin:
        annee, mois = int(debut[:4]), int(debut[5:7])
        if mois == 12:
            suivant = f"{annee + 1}-01-01"
        else:
            suivant = f"{annee}-{mois + 1:02d}-01"
        periodes.append((debut, min(suivant, fin)))
        debut = suivant
    return periodes


def valeur(entite, attribut):
    return entite.get(attribut, {}).get("value")


def recuperer_liste(type_entite):
    """Liste des parkings ou des stations, avec nom, capacité et position."""
    r = requests.get(f"{API}/entities", params={"type": type_entite, "limit": 1000}, timeout=30)
    r.raise_for_status()
    liste = []
    for e in r.json():
        if type_entite == "OffStreetParking":
            nom, total = valeur(e, "name"), valeur(e, "totalSpotNumber")
        else:
            nom, total = valeur(e, "address")["streetAddress"], valeur(e, "totalSlotNumber")
        longitude, latitude = valeur(e, "location")["coordinates"]
        # certains parkings n'ont pas de capteur : aucune mesure à récupérer
        mesure = SOURCES[type_entite][1][0] in e
        liste.append({"id": e["id"], "nom": nom.strip(), "total": total, "latitude": latitude,
                      "longitude": longitude, "type": valeur(e, "typology") or "", "mesure": mesure})
    return liste


def telecharger(tache):
    """Télécharge un mois pour un parking (ou relit le fichier s'il existe déjà)."""
    identifiant, attributs, debut, fin = tache
    fichier = os.path.join(BRUT, f"{identifiant.replace(':', '_')}_{debut}_{fin}.json")
    if os.path.exists(fichier):
        return True
    parametres = {
        "timerel": "between",
        "timeAt": debut + "T00:00:00Z",
        "endTimeAt": fin + "T00:00:00Z",
        "attrs": ",".join(attributs),
        "options": "aggregatedValues",
        "aggrMethods": "avg,min,max,totalCount",
        "aggrPeriodDuration": "PT1H",
    }
    for essai in range(3):
        try:
            r = requests.get(f"{API}/temporal/entities/{identifiant}", params=parametres, timeout=90)
            if r.status_code == 200:
                with open(fichier + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(r.json(), f)
                os.replace(fichier + ".tmp", fichier)
                return True
            erreur = r.status_code
        except (requests.RequestException, ValueError) as e:
            erreur = type(e).__name__
        time.sleep(5 * (essai + 1))
    print(f"ECHEC {identifiant} {debut} : {erreur}", flush=True)
    return False


def lire_heures(identifiant, attribut, periodes):
    """Regroupe les fichiers bruts : {heure: {avg, min, max, totalCount}}."""
    heures = {}
    for debut, fin in periodes:
        fichier = os.path.join(BRUT, f"{identifiant.replace(':', '_')}_{debut}_{fin}.json")
        if not os.path.exists(fichier):
            continue
        with open(fichier, encoding="utf-8") as f:
            mesures = json.load(f).get(attribut, {})
        for methode in ("avg", "min", "max", "totalCount"):
            for nombre, heure, _ in mesures.get(methode, []):
                heures.setdefault(heure, {})[methode] = nombre
    return heures


def ecrire_csv(nom, liste, attributs, periodes):
    """Écrit le fichier des parkings/stations et le fichier des mesures."""
    with open(os.path.join(DOSSIER, f"{nom}_liste.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(liste[0]), delimiter=";")
        w.writeheader()
        w.writerows(liste)

    colonnes = ["heure_utc", "id"]
    for a in attributs:
        colonnes += [f"{a}_moy", f"{a}_min", f"{a}_max", f"{a}_nb"]
    nb = 0
    with gzip.open(os.path.join(DOSSIER, f"{nom}_heures.csv.gz"), "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(colonnes)
        for p in liste:
            series = [lire_heures(p["id"], a, periodes) for a in attributs]
            for heure in sorted(set().union(*series)):
                ligne = [heure, p["id"].split(":")[-1]]   # identifiant court : fichier plus léger
                for s in series:
                    m = s.get(heure, {})
                    moyenne = m.get("avg")
                    ligne += ["" if moyenne is None else round(moyenne, 2),
                              m.get("min", ""), m.get("max", ""), m.get("totalCount", "")]
                w.writerow(ligne)
                nb += 1
    print(f"{nom}_heures.csv.gz : {nb} lignes", flush=True)


def main():
    os.makedirs(BRUT, exist_ok=True)
    periodes = decouper_en_mois(DEBUT, FIN)
    echecs = 0
    for type_entite, (nom, attributs) in SOURCES.items():
        liste = recuperer_liste(type_entite)
        taches = [(p["id"], attributs, d, f) for p in liste if p["mesure"] for d, f in periodes]
        print(f"{nom} : {len(liste)} lieux, {len(taches)} requêtes", flush=True)
        with ThreadPoolExecutor(NB_REQUETES) as pool:
            for i, ok in enumerate(pool.map(telecharger, taches), 1):
                echecs += not ok
                if i % 50 == 0:
                    print(f"  {i}/{len(taches)}", flush=True)
        ecrire_csv(nom, liste, attributs, periodes)
    print(f"Terminé, {echecs} échec(s).", flush=True)
    sys.exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
