# Agent 1 : collecte d'offres de missions freelance

Collecte des offres de missions (tous domaines : tech, design, vidéo, rédaction, IA, conseil…) et les écrit dans un CSV que le dashboard de matching (`agent3-dashboard-matching/`) charge tel quel.

Première source : **Freelancer.com**, via son API publique en lecture. Pas de compte, pas de navigateur, pas de contournement anti-robot : une requête à la fois, une pause de 1,5 à 3 s entre deux pages, arrêt immédiat si l'API répond 401, 403 ou 429.

## Lancer

```bash
cd agent1-scraper-offres
pip install -r requirements.txt
python cli.py collect                      # toutes les recherches de recherches.txt -> data/offres.csv
python cli.py collect "logo design" -n 30  # une seule recherche, 30 offres max
python -m pytest -q                        # tests (sans réseau)
```

Puis, dans le dashboard de matching, chargez `agent1-scraper-offres/data/offres.csv` comme fichier d'offres.

## Ce que contient le CSV

Séparateur `,`, UTF-8 avec BOM (dans Excel : Données > À partir d'un fichier texte/CSV). Les 12 premières colonnes sont celles du format décrit dans `agent3-dashboard-matching/README.md` :

`id, titre, description, domaine, budget_min, budget_max, devise, type_prix, heures_estimees, plateforme, date, url`

Puis des colonnes d'information : `categorie` (famille Freelancer, ex. « Websites, IT & Software »), `competences`, `nb_propositions` (concurrence sur l'offre), `devise_origine`, `budget_min_origine`, `budget_max_origine`, `recherche`, `collecte_le`.

Choix faits :

- **Domaine** : déduit des compétences déclarées sur l'offre (ex. « Logo Design » → `Graphiste (logo)`), voir `agent/domaines.py`. Une offre hors des 10 métiers du scraper Fiverr (IA, conseil, photo…) est quand même gardée, avec un domaine vide : le matching la classe « Non classé » pour l'instant.
- **Devise** : les budgets sont convertis en USD avec le taux que Freelancer donne dans sa réponse ; le montant d'origine reste dans les colonnes `…_origine`.
- **Offres à l'heure** : `heures_estimees` = engagement hebdomadaire indiqué par le client, sinon 20 h (`--heures-defaut`).
- **Doublons** : une offre trouvée par plusieurs recherches n'apparaît qu'une fois.

## Ajouter une plateforme

1. Une classe `Source` dans `agent/sources/` (méthode `search(query, max_results)` qui renvoie des `Offre`), sur le modèle de `freelancer.py`.
2. Une entrée dans `SOURCES` (`agent/sources/__init__.py`).
3. Ses frais de vente dans `FRAIS_VENTE` (`agent3-dashboard-matching/matching/config.py`).

Avant d'ajouter un site, lire ses conditions d'utilisation et préférer une API ou un flux RSS officiel. Pistes : Codeur.com, PeoplePerHour, Malt (pas d'API publique).
