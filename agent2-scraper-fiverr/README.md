# Scoring de freelances Fiverr

Collecte les offres de freelances sur Fiverr, puis classe chaque freelance avec une note sur 100
qui combine son **prix** et ses **compétences** (note, expérience, niveau, et lecture des avis
par Claude). Résultats en CSV et dans un dashboard Streamlit.

Projet réalisé dans le cadre d'un cours de webscraping.

## Ce qui est collecté

| Source | Données | Vitesse |
|---|---|---|
| Pages de recherche (`bulk`) | nom affiché, pseudo, compétence principale, titre de l'offre, prix de départ, note, nombre d'avis, niveau, pays, lien | ~48 profils par page, quelques secondes par page, pas de blocage observé |
| Pages de gig (`scrape`) | en plus : prénom + nom, prix des 3 packages, délai, compétences, langues, description, ~10 avis rédigés (note, pays, date, client fidèle, montant de la commande) | 25 à 45 s par page, vérifications anti-robot possibles |

Les données sont lues dans le JSON que Fiverr intègre à ses pages (`perseus-initial-props`
et blocs schema.org), plus stable que le HTML affiché.

## Installation

Python 3.10 ou plus récent.

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

Pour l'analyse des avis par Claude (facultatif) : `ant auth login`, ou une variable
d'environnement `ANTHROPIC_API_KEY`. Sans identifiants, une analyse par mots-clés est utilisée.

## Utilisation

### 1. Lancer Chrome pour la collecte

Fiverr reconnaît le Chromium de Playwright sur les pages de gig. On lance donc Chrome à la main,
avec un profil séparé, et l'outil s'y branche (Windows) :

```bat
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="%CD%\data\chrome-profile"
```

Ouvrez fiverr.com dans cette fenêtre et laissez-la ouverte. Ne vous connectez pas à votre compte Fiverr.

### 2. Collecter

```bash
# Collecte rapide : toutes les recherches de recherches.txt, 3 pages chacune
python cli.py bulk --pages 3 --cdp http://localhost:9222

# Collecte détaillée d'une recherche (avis, compétences, nom complet)
python cli.py scrape "logo design" --skill "Graphiste (logo)" --max 20 --cdp http://localhost:9222

# Même chose sans surveillance : un gig bloqué est sauté et repris au prochain lancement
python cli.py scrape "logo design" --skill "Graphiste (logo)" --max 20 --cdp http://localhost:9222 --auto

# Test court : quels champs sont bien remplis sur 5 gigs ?
python cli.py check "logo design" --cdp http://localhost:9222
```

`recherches.txt` contient une recherche par ligne : `mot-clé Fiverr ; compétence principale`.

### 3. Analyser, classer, exporter

```bash
python cli.py analyze                    # lit les avis des profils détaillés
python cli.py rank --query "logo design" # classement dans le terminal
python cli.py export freelances.csv      # CSV ; s'ouvre dans Excel
streamlit run dashboard.py               # dashboard
```

## Le score sur 100

**Score = 40 % prix + 60 % compétences** (réglable : `--w-price`, ou le curseur du dashboard).

- **Prix** : rang du prix de départ parmi les freelances de la même recherche
  (le moins cher = 100, le plus cher = 0).
- **Compétences** :
  - 35 % note corrigée : moyenne bayésienne, pour qu'un 5,0 sur 3 avis ne passe pas devant
    un 4,9 sur 800 avis (4,0 → 0 point, 5,0 → 100 points) ;
  - 20 % expérience : nombre d'avis, échelle logarithmique (1 000 avis = 100) ;
  - 15 % niveau Fiverr : nouveau 20, niveau 1 45, niveau 2 70, Top Rated 90, Pro 100 ;
  - 30 % analyse des avis : Claude lit les avis, la description et les compétences, et rend un
    score, les compétences confirmées, les points forts, les points faibles et les alertes.
    Sans avis rédigés, ces 30 % sont répartis sur les trois autres critères.

Les poids sont en haut de `agent/scoring.py`.

## Organisation du code

```
cli.py                     commandes (bulk, scrape, check, analyze, rank, export)
dashboard.py               dashboard Streamlit
recherches.txt             recherches à collecter avec bulk
agent/
  models.py                Freelancer, Review
  db.py                    base SQLite (data/freelances.db)
  scoring.py               calcul du score /100
  analyzer.py              analyse des avis (Claude ou heuristique)
  sources/
    base.py                interface commune à tous les sites
    fiverr.py              collecte et lecture des pages Fiverr
    jsonwalk.py            outils pour fouiller le JSON des pages
tests/                     tests hors ligne : python -m pytest
```

Pour ajouter un autre site (Malt, Upwork…), il suffit d'écrire une classe `Source` dans
`agent/sources/` et de l'ajouter à `SOURCES` : le score, l'export et le dashboard restent identiques.

## Limites et choix de collecte

- **Conditions d'utilisation** : celles de Fiverr interdisent la collecte automatisée. Cet outil
  est un exercice pédagogique, à utiliser sur de petits volumes.
- **Anti-robot** : les pages de gig sont protégées par PerimeterX. L'outil ne contourne pas cette
  protection : une vérification est faite à la main (mode normal), ou le gig est sauté (`--auto`).
- **Rythme et cache** : pauses aléatoires entre les pages (8-15 s en recherche, 25-45 s sur les
  gigs), et chaque page est gardée dans `data/raw/` pour ne jamais être téléchargée deux fois.
  Les pages de blocage sont gardées dans `data/raw/fiverr/_bloquees/` pour diagnostic.
- **Avis** : seuls ceux affichés sur la page du gig (5 à 10) sont lus.
- **Notes** : presque toutes entre 4,7 et 5 sur Fiverr ; sans avis rédigés, le classement dépend
  donc surtout du prix.
