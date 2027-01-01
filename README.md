# SAE 15 : parkings voitures et vélos de Montpellier (2026)

Mini-projet « Traiter des données », BUT R&T, IUT de Béziers.

**Voir la page web : https://elmehdiuotz.github.io/sae15-parkings-montpellier/**

| Fichier | Contenu |
|---|---|
| `index.html` | la page web : réponses à la mairie, carte et graphiques |
| `collecte.py` | téléchargement des données depuis l'API |
| `outils.py` | fonctions de lecture et de calcul |
| `page_web.py` | calcule les résultats et fabrique `index.html` |
| `modele.html` | textes, mise en forme et graphiques de la page |
| `data/voitures_liste.csv`, `data/velos_liste.csv` | nom, capacité et position des parkings et des stations |
| `data/voitures_heures.csv.gz`, `data/velos_heures.csv.gz` | mesures heure par heure (heures en UTC), CSV compressés en gzip |

## Refaire la page

```
pip install requests tzdata
python page_web.py
```

Puis ouvrir `index.html` dans un navigateur. La carte a besoin d'internet.

`python collecte.py` télécharge à nouveau les données (environ 40 minutes). Il reprend où il s'est arrêté en cas de coupure.

Source : [API open data de Montpellier](https://portail-api.montpellier.fr/). Fond de carte : Plan IGN.
