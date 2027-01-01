# SAE 15 : parkings voitures et vélos de Montpellier (2026)

Mini-projet « Traiter des données », BUT R&T, IUT de Béziers.

**Le résultat est dans [analyse.ipynb](analyse.ipynb)** (GitHub l'affiche directement).

| Fichier | Contenu |
|---|---|
| `analyse.ipynb` | graphiques, calculs et conclusions |
| `outils.py` | fonctions de lecture et de calcul |
| `collecte.py` | téléchargement des données depuis l'API |
| `data/voitures_liste.csv`, `data/velos_liste.csv` | nom, capacité et position des parkings et des stations |
| `data/voitures_heures.csv.gz`, `data/velos_heures.csv.gz` | mesures heure par heure (heures en UTC), CSV compressés en gzip |

## Relancer l'analyse

```
pip install requests matplotlib notebook tzdata
jupyter notebook analyse.ipynb
```

`python collecte.py` télécharge à nouveau les données (environ 40 minutes). Il reprend où il s'est arrêté en cas de coupure.

Source : [API open data de Montpellier](https://portail-api.montpellier.fr/).
