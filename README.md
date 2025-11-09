Web Scraping Lab - Introduction avec BeautifulSoup
  
Bienvenue dans mon repository GitHub dédié au Lab 4 d'Algorithmique pour le Master 1 en 2025 ! Ce projet est une implémentation des exercices sur le web scraping en Python, en utilisant la bibliothèque BeautifulSoup.
Je suis DARKQUAD, un passionné de développement et d'automatisation. Ce repo contient des scripts pour extraire des données de sites web de manière éthique et efficace. Il est basé sur un cours couvrant les bases du scraping, les bonnes pratiques, et des challenges progressifs.
📖 Description
Ce laboratoire explore les techniques d'extraction de données web automatisée. Nous utilisons :

Requests pour les requêtes HTTP.
BeautifulSoup pour parser le HTML.
Pandas & NumPy pour la manipulation et l'analyse des données.

Points clés du cours :

Définition et éthique du scraping (respecter robots.txt, limiter les requêtes).
Navigation dans l'arbre DOM (parents, enfants, siblings).
Sélecteurs CSS avancés et gestion des erreurs.
Bonnes pratiques : retries, delays aléatoires, sessions robustes.

Le repo inclut des scripts pour les exercices listés ci-dessous, avec des exemples sur des sites comme books.toscrape.com, quotes.toscrape.com et fake-jobs.
🚀 Installation

Clonez le repository :textgit clone https://github.com/DARKQUAD/web-scraping-lab.git
cd web-scraping-lab
Créez un environnement virtuel (recommandé) :textpython -m venv venv
source venv/bin/activate  # Sur Unix/Mac
venv\Scripts\activate     # Sur Windows
Installez les dépendances :textpip install requests beautifulsoup4 lxml pandas numpy

🛠 Usage
Exécutez les scripts individuels pour chaque exercice. Par exemple :
textpython exercice1_books_scraper.py
Assurez-vous de respecter les limites des sites web. Ajoutez des delays pour éviter les blocages :
pythonimport time
time.sleep(2)  # Pause de 2 secondes entre requêtes
Exemples de Code de Base
Voici un rappel simple d'un script de base avec BeautifulSoup :
pythonimport requests
from bs4 import BeautifulSoup

url = "https://example.com"
response = requests.get(url)
if response.status_code == 200:
    soup = BeautifulSoup(response.content, 'html.parser')
    # Extraction exemple
    titles = soup.find_all('h1')
    for title in titles:
        print(title.get_text(strip=True))
else:
    print(f"Erreur {response.status_code}")
📋 Table des Exercices & Challenges
Voici la liste des exercices implémentés, avec leurs objectifs et challenges. Chaque exercice a son propre fichier Python dans le dossier exercices/.

































































ExerciceSite CibleObjectif PrincipalChallenge1: Books to Scrape - Extraction complètebooks.toscrape.comExtraire titre, prix, note, catégorie, description, stock et URL image pour chaque livre.Gérer la pagination automatique, structurer en JSON hiérarchique, gérer erreurs 404, sauvegarde avec timestamp.2: Quotes to Scrape - Graphe de donnéesquotes.toscrape.comExtraire citations, auteurs, bios, dates et relations (Citation → Auteur → Tags).Système de cache, graphe de relations (export GraphML/GEXF), détecter auteurs les plus cités.3: Fake Jobs - Filtres avancésfake-jobsExtraire offres contenant "Python", nettoyer dates, classer par contrat/localisation.Filtres dynamiques en CLI, détection doublons, stats par ville/contrat, export CSV UTF-8.4: Analyse de marché livresquebooks.toscrape.comCalculer prix moyen par note/catégorie, tendances, ruptures de stock, distribution ratings.Rapport PDF avec Matplotlib, visualisations interactives, alertes prix, corrélation note/prix.5: Navigation catégorielle avancéebooks.toscrape.comCartographier arborescence catégories, calculer stats (livres, prix min/max/moyen).Arbre hiérarchique, détecter sous-représentées, recherche full-text, export JSON nested.6: Scraper résilientbooks.toscrape.comSystème de retry, timeouts adaptatifs, logger succès/échecs, sauvegarde progression.Reprise sur interruption, limitation débit, détection blocage IP, rapport performance.7: Pipeline de data cleaningbooks.toscrape.comNettoyer/standardiser champs, valider cohérence, corriger encodages, rapport qualité.Détection anomalies, imputation manquants, validation croisée, métriques automatisées.8: Scraping multi-sourcesMulti-sites (books, quotes, fake-jobs)Architecture modulaire, unification format, gestion schémas, comparaison performances.Plugins dynamiques (YAML/JSON), parallel processing, agrégation intelligente.9: Authentification et sessionsquotes.toscrape.com/loginGérer login, session active, accès protégé, cookies/tokens.Automatisation login/logout, refresh session, gestion CAPTCHAs simples, sécurisation credentials.
⚠️ Éthique & Bonnes Pratiques

Respectez robots.txt : Vérifiez toujours avant de scraper.
Limitez les requêtes : Utilisez des delays aléatoires (1-3 secondes).
Gestion d'erreurs : Implémentez des retries pour les codes 429/500+.
Test local : Testez sur de petites échelles avant de scaler.
Légal : Ce repo est éducatif ; n'utilisez pas pour des fins commerciales sans permission.

📊 Visualisations
Exemple de visualisation générée (de l'exercice 4) :

Échec du chargement de l'imageVoir le lien
(Placeholder : Remplacez par un vrai graph généré avec Matplotlib.)
🤝 Contributing
Contributions bienvenues ! Forkez le repo, créez une branche, et soumettez une Pull Request. Assurez-vous que le code respecte PEP8.

Issues : Rapportez bugs ou suggestions.
Améliorations : Ajoutez de nouveaux challenges ou optimisations.
