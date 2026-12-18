# mali_to_miami

Projet de groupe du cours de **webscraping**.

L'idée : récupérer des **offres de missions** freelance d'un côté, des **profils de freelances** de l'autre,
puis proposer pour chaque offre les freelances qui conviennent le mieux.

## Comment ça marche

Le projet est découpé en 3 agents. Chacun a son dossier, et chaque dossier a son propre `README.md`
qui explique comment l'installer et le lancer.

```
 Agent 1 : offres de missions ──┐
                                ├──>  Agent 3 : dashboard de matching
 Agent 2 : profils freelances ──┘
```

| N° | Dossier | Ce qu'il fait | Ce qu'il produit |
|---|---|---|---|
| 1 | [`agent1-scraper-offres/`](agent1-scraper-offres/) | Collecte des offres de missions sur Freelancer.com | `data/offres.csv` |
| 2 | [`agent2-scraper-fiverr/`](agent2-scraper-fiverr/) | Collecte les freelances sur Fiverr et leur donne une note sur 100 | `data/freelances.csv` |
| 3 | [`agent3-dashboard-matching/`](agent3-dashboard-matching/) | Associe chaque offre aux 3 meilleurs freelances | Dashboard Streamlit et [page en ligne](https://maqs-1.github.io/mali_to_miami/agent3-dashboard-matching/dashboard.html) |

## Démarrer

Il faut **Python 3.10 ou plus récent** et **Git**.

```bash
git clone https://github.com/Maqs-1/mali_to_miami.git
cd mali_to_miami
```

Ensuite, allez dans le dossier de l'agent qui vous intéresse et suivez son `README.md`. Par exemple :

```bash
cd agent1-scraper-offres
pip install -r requirements.txt
```

## Les noms de branches

Une branche par agent, avec le même nom que son dossier :

| Branche | Sert à |
|---|---|
| `main` | La version validée du projet. On ne travaille jamais directement dessus. |
| `agent1-scraper-offres` | Travail sur l'agent 1 |
| `agent2-scraper-fiverr` | Travail sur l'agent 2 |
| `agent3-dashboard-matching` | Travail sur l'agent 3 |
| `docs-...` | Documentation commune (comme ce fichier) |

Pour un nouvel agent : `agent4-<ce-qu-il-fait>`, en minuscules, avec des tirets.

## Proposer une modification, pas à pas

```bash
git checkout main
git pull                                  # récupérer la dernière version
git checkout -b agent1-scraper-offres     # ou: git checkout agent1-scraper-offres si elle existe déjà
# ... modifier les fichiers ...
git add .
git commit -m "Agent 1 : ce que j'ai changé"
git push -u origin agent1-scraper-offres
```

Puis sur GitHub, ouvrez une **Pull Request** vers `main`. Un autre membre la relit, puis on la fusionne.

## À ne jamais mettre sur GitHub

Le dépôt est **public**. Ne committez jamais :

- les données collectées (dossiers `data/`, fichiers `.csv`, bases `.db`) ;
- les profils de navigateur ;
- les clés d'API ou mots de passe (fichiers `.env`).

Chaque dossier a un fichier `.gitignore` qui les exclut déjà. Seuls des petits fichiers d'exemple **fictifs** sont autorisés.
