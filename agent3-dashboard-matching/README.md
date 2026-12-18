# Matching offres ↔ freelances

Dashboard qui réunit les **offres de missions** (agent 1, à venir) et les **freelances** (agent 2, `agent2-scraper-fiverr/`) et propose pour chaque offre les 3 freelances qui donnent le meilleur équilibre entre marge et qualité.

## Voir le dashboard sans rien installer

**[Ouvrir le dashboard en ligne](https://maqs-1.github.io/mali_to_miami/agent3-dashboard-matching/dashboard.html)**

`dashboard.html` est une page autonome : elle s'ouvre dans n'importe quel navigateur (double-clic) et contient tout le calcul. Les réglages (métier, recherche, marge cible, poids de la marge) recalculent les matches dans la page.

C'est une **photo des données du 18/12/2026** : 271 offres Freelancer.com et 936 freelances Fiverr, avec leurs noms, pseudos et liens publics. Exception à la règle « pas de données collectées sur GitHub », validée par Max pour que le groupe puisse voir le résultat. Pour la mettre à jour, il faut régénérer le fichier avec de nouveaux exports.

## Lancer la version Streamlit

```bash
cd agent3-dashboard-matching
pip install -r requirements.txt
streamlit run app.py
```

Dans la barre de gauche, chargez l'export des freelances (`python cli.py export` dans `agent2-scraper-fiverr/`) ou placez-le dans `data/freelances.csv`. Sans agent 1, le dashboard utilise `data/offres_exemple.csv` : 15 offres **fictives** pour tester.

Tests : `python -m pytest -q`

## Comment un match est calculé

1. **Métier.** Chaque offre est rangée dans l'un des 10 métiers du scraper Fiverr (`matching/domaines.py`). Si l'agent 1 remplit la colonne `domaine` avec un nom de métier exact, il est repris tel quel ; sinon le métier est deviné par mots-clés dans le titre et la description.
2. **Prix client** = milieu de la fourchette de budget, en USD. Pour une offre à l'heure : tarif horaire moyen × `heures_estimees`.
3. **Marge** (règles du classeur de pilotage, `matching/config.py`) :
   - frais de vente = 10 % du prix client, 5 $ minimum (Freelancer) ;
   - achat = tarif Fiverr + 5,5 %, + 3,5 $ si la commande fait moins de 200 $ ;
   - marge = prix client − frais de vente − achat.
   Exemple : 65 − 6,50 − 24,60 = 33,90 $ (52 %).
4. **Filtre** : même métier et marge positive.
5. **Score /100** = 50 % score marge + 50 % qualité.
   - score marge = 100 × taux de marge / marge cible (40 %), plafonné à 100 ;
   - qualité = `score_competences` du scraper (note, nombre d'avis, niveau, avis).
6. On garde les 3 meilleurs freelances par offre.

Le tarif Fiverr est le forfait de base du gig : la marge réelle sera souvent plus basse. Tous les réglages (marge cible, poids, frais, taux EUR → USD) se changent dans la barre de gauche.

## Format attendu des offres (pour l'agent 1)

Un CSV (séparateur `;` ou `,`, UTF-8), une ligne par offre :

| Colonne | Obligatoire | Exemple | Remarque |
|---|---|---|---|
| `id` | oui | `FL-123456` | identifiant unique |
| `titre` | oui | `Logo pour un café` | |
| `description` | conseillé | `Logo vectoriel…` | aide à trouver le métier |
| `domaine` | non | `Graphiste (logo)` | un des 10 métiers, sinon laissé vide |
| `budget_min` | oui* | `50` | *au moins une des deux bornes |
| `budget_max` | oui* | `80` | |
| `devise` | oui | `USD` | autre devise : taux à saisir dans le dashboard |
| `type_prix` | oui | `forfait` ou `heure` | |
| `heures_estimees` | si `heure` | `10` | |
| `plateforme` | oui | `freelancer` | fixe les frais de vente |
| `date` | conseillé | `2026-12-18` | date de publication |
| `url` | conseillé | | lien vers l'offre |

Pour une nouvelle plateforme d'offres, ajoutez ses frais dans `FRAIS_VENTE` (`matching/config.py`). Une plateforme absente utilise les frais de Freelancer.
