import requests
from bs4 import BeautifulSoup
import json
import time
from datetime import datetime
import re
from urllib.parse import urljoin, urlparse
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from queue import Queue
import logging

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraping.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

class BooksToScrapeScraper:
    def __init__(self, max_workers=8, request_delay=0.3):
        self.base_url = "https://books.toscrape.com/"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.books_data = []
        self.max_workers = max_workers
        self.request_delay = request_delay
        self.last_request_time = 0
        self.lock = threading.Lock()
        self.processed_urls = set()
        self.url_lock = threading.Lock()
        
    def rate_limited_request(self, url):
        """Effectue une requête avec rate limiting"""
        with self.lock:
            current_time = time.time()
            time_since_last_request = current_time - self.last_request_time
            if time_since_last_request < self.request_delay:
                time.sleep(self.request_delay - time_since_last_request)
            
            try:
                response = self.session.get(url, timeout=10)
                self.last_request_time = time.time()
                return response
            except requests.RequestException as e:
                logging.error(f"Erreur requête {url}: {e}")
                return None
    
    def convert_rating_to_numeric(self, rating_class):
        """Convertit la classe de rating en note numérique"""
        rating_map = {
            'One': 1,
            'Two': 2,
            'Three': 3,
            'Four': 4,
            'Five': 5
        }
        
        for key, value in rating_map.items():
            if key in rating_class:
                return value
        return 0
    
    def extract_stock_quantity(self, stock_text):
        """Extrait le nombre d'exemplaires disponibles"""
        match = re.search(r'\((\d+) available\)', stock_text)
        if match:
            return int(match.group(1))
        return 0
    
    def extract_price(self, price_text):
        """Extrait et convertit le prix en float"""
        match = re.search(r'£([\d.]+)', price_text)
        if match:
            return float(match.group(1))
        return 0.0
    
    def get_book_detail(self, book_url):
        """Récupère les détails d'un livre depuis sa page détaillée"""
        # Éviter les doublons
        with self.url_lock:
            if book_url in self.processed_urls:
                return None
            self.processed_urls.add(book_url)
        
        response = self.rate_limited_request(book_url)
        if not response or response.status_code == 404:
            logging.warning(f"Page 404 ou erreur: {book_url}")
            return None
            
        try:
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extraction des données détaillées
            book_detail = {}
            
            # Titre
            title_element = soup.find('h1')
            book_detail['title'] = title_element.text.strip() if title_element else ''
            
            # Prix
            price_element = soup.find('p', class_='price_color')
            book_detail['price'] = self.extract_price(price_element.text) if price_element else 0.0
            
            # Note
            rating_element = soup.find('p', class_='star-rating')
            if rating_element:
                rating_classes = rating_element.get('class', [])
                book_detail['rating'] = self.convert_rating_to_numeric(' '.join(rating_classes))
            else:
                book_detail['rating'] = 0
            
            # Catégories
            breadcrumb = soup.find('ul', class_='breadcrumb')
            if breadcrumb:
                categories = breadcrumb.find_all('a')
                if len(categories) >= 2:
                    book_detail['main_category'] = categories[1].text.strip()
                    book_detail['secondary_category'] = categories[2].text.strip() if len(categories) > 2 else ''
                else:
                    book_detail['main_category'] = ''
                    book_detail['secondary_category'] = ''
            else:
                book_detail['main_category'] = ''
                book_detail['secondary_category'] = ''
            
            # Description
            description_meta = soup.find('meta', attrs={'name': 'description'})
            if description_meta:
                book_detail['description'] = description_meta.get('content', '').strip()
            else:
                product_description = soup.find('div', id='product_description')
                if product_description:
                    next_p = product_description.find_next_sibling('p')
                    book_detail['description'] = next_p.text.strip() if next_p else ''
                else:
                    book_detail['description'] = ''
            
            # Stock
            stock_element = soup.find('p', class_='instock availability')
            if stock_element:
                book_detail['stock'] = self.extract_stock_quantity(stock_element.text)
            else:
                book_detail['stock'] = 0
            
            # Image HD
            image_element = soup.find('div', class_='item').find('img') if soup.find('div', class_='item') else None
            if image_element:
                image_src = image_element.get('src', '')
                book_detail['image_url'] = urljoin(book_url, image_src)
            else:
                book_detail['image_url'] = ''
            
            # URL détaillée
            book_detail['detail_url'] = book_url
            
            logging.info(f"✓ Livre scrapé: {book_detail['title'][:50]}...")
            return book_detail
            
        except Exception as e:
            logging.error(f"Erreur parsing {book_url}: {e}")
            return None
    
    def scrape_category_page(self, page_url):
        """Scrape une page de catégorie et retourne les URLs des livres (thread-safe)"""
        response = self.rate_limited_request(page_url)
        if not response:
            return []
            
        try:
            soup = BeautifulSoup(response.content, 'html.parser')
            books_urls = []
            
            # Trouver tous les livres sur la page
            books = soup.find_all('article', class_='product_pod')
            for book in books:
                link = book.find('h3').find('a') if book.find('h3') else None
                if link and link.get('href'):
                    book_url = urljoin(page_url, link['href'])
                    books_urls.append(book_url)
            
            # Vérifier s'il y a une page suivante
            next_button = soup.find('li', class_='next')
            if next_button:
                next_link = next_button.find('a')
                if next_link and next_link.get('href'):
                    next_page_url = urljoin(page_url, next_link['href'])
                    logging.info(f"Page suivante trouvée: {next_page_url}")
                    # Récursivement scraper la page suivante
                    books_urls.extend(self.scrape_category_page(next_page_url))
            
            return books_urls
            
        except Exception as e:
            logging.error(f"Erreur scraping catégorie {page_url}: {e}")
            return []
    
    def scrape_category_worker(self, category):
        """Worker pour scraper une catégorie complète"""
        category_name, category_url = category
        logging.info(f"Scraping de la catégorie: {category_name}")
        
        books_urls = self.scrape_category_page(category_url)
        logging.info(f"  {category_name}: {len(books_urls)} livres trouvés")
        
        return books_urls
    
    def scrape_books_worker(self, book_url):
        """Worker pour scraper un livre individuel"""
        book_data = self.get_book_detail(book_url)
        return book_data
    
    def scrape_all_categories(self):
        """Scrape toutes les catégories en parallèle"""
        logging.info("Récupération des catégories...")
        
        response = self.rate_limited_request(self.base_url)
        if not response:
            return []
            
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Trouver toutes les catégories
        categories_section = soup.find('ul', class_='nav-list').find('ul')
        categories = categories_section.find_all('a') if categories_section else []
        
        categories_list = []
        for category in categories:
            category_name = category.text.strip()
            category_url = urljoin(self.base_url, category['href'])
            categories_list.append((category_name, category_url))
        
        # Scraper les catégories en parallèle
        all_books_urls = []
        with ThreadPoolExecutor(max_workers=min(3, self.max_workers)) as executor:
            future_to_category = {
                executor.submit(self.scrape_category_worker, category): category[0] 
                for category in categories_list
            }
            
            for future in as_completed(future_to_category):
                category_name = future_to_category[future]
                try:
                    books_urls = future.result()
                    all_books_urls.extend(books_urls)
                    logging.info(f"✓ Catégorie '{category_name}' terminée: {len(books_urls)} URLs")
                except Exception as e:
                    logging.error(f"Erreur catégorie '{category_name}': {e}")
        
        # Supprimer les doublons
        unique_urls = list(set(all_books_urls))
        logging.info(f"Total URLs uniques: {len(unique_urls)}")
        
        return unique_urls
    
    def scrape_all_books_details(self, books_urls):
        """Scrape tous les détails des livres en parallèle"""
        logging.info(f"Début du scraping des détails de {len(books_urls)} livres...")
        
        successful_books = 0
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Soumettre toutes les tâches
            future_to_url = {
                executor.submit(self.scrape_books_worker, url): url 
                for url in books_urls
            }
            
            # Traiter les résultats au fur et à mesure
            for future in as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    book_data = future.result()
                    if book_data:
                        with self.lock:
                            self.books_data.append(book_data)
                            successful_books += 1
                            
                        if successful_books % 10 == 0:
                            logging.info(f"Progression: {successful_books}/{len(books_urls)} livres scrapés")
                            
                except Exception as e:
                    logging.error(f"Erreur sur {url}: {e}")
        
        logging.info(f"Scraping terminé! {successful_books}/{len(books_urls)} livres extraits avec succès")
        return successful_books
    
    def scrape_all_books(self):
        """Scrape tous les livres de toutes les catégories avec multithreading"""
        start_time = time.time()
        
        # Étape 1: Scraper toutes les URLs des livres
        books_urls = self.scrape_all_categories()
        
        if not books_urls:
            logging.error("Aucune URL de livre trouvée!")
            return
        
        # Étape 2: Scraper les détails de tous les livres en parallèle
        successful_books = self.scrape_all_books_details(books_urls)
        
        end_time = time.time()
        logging.info(f"Temps total: {end_time - start_time:.2f} secondes")
        logging.info(f"Taux de réussite: {(successful_books/len(books_urls))*100:.1f}%")
    
    def save_to_json(self):
        """Sauvegarde les données en JSON avec timestamp"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"books_to_scrape_{timestamp}.json"
        
        # Structure hiérarchique par catégorie
        structured_data = {}
        
        for book in self.books_data:
            main_category = book.get('main_category', 'Non catégorisé')
            secondary_category = book.get('secondary_category', 'Non catégorisé')
            
            if main_category not in structured_data:
                structured_data[main_category] = {}
            
            if secondary_category not in structured_data[main_category]:
                structured_data[main_category][secondary_category] = []
            
            structured_data[main_category][secondary_category].append(book)
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(structured_data, f, ensure_ascii=False, indent=2)
        
        logging.info(f"Données sauvegardées dans: {filename}")
        return filename

def main():
    # Configuration
    MAX_WORKERS = 8  # Nombre de threads parallèles
    REQUEST_DELAY = 0.2  # Délai entre les requêtes en secondes
    
    print("=== Books to Scrape - Scraper Multithread ===")
    print(f"Configuration: {MAX_WORKERS} workers, délai: {REQUEST_DELAY}s")
    
    scraper = BooksToScrapeScraper(
        max_workers=MAX_WORKERS,
        request_delay=REQUEST_DELAY
    )
    
    # Lancer le scraping
    scraper.scrape_all_books()
    
    # Sauvegarder les résultats
    if scraper.books_data:
        filename = scraper.save_to_json()
        
        # Afficher un résumé détaillé
        print(f"\n=== RÉSUMÉ FINAL ===")
        print(f"Livres extraits avec succès: {len(scraper.books_data)}")
        
        # Statistiques par catégorie
        categories = {}
        ratings = {}
        price_total = 0
        
        for book in scraper.books_data:
            cat = book.get('main_category', 'Inconnue')
            categories[cat] = categories.get(cat, 0) + 1
            
            rating = book.get('rating', 0)
            ratings[rating] = ratings.get(rating, 0) + 1
            
            price_total += book.get('price', 0)
        
        print("\nRépartition par catégorie:")
        for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
            print(f"  {cat}: {count} livres")
        
        print("\nRépartition par note:")
        for rating in sorted(ratings.keys()):
            count = ratings[rating]
            print(f"  {rating}/5: {count} livres")
        
        print(f"\nPrix moyen: £{price_total/len(scraper.books_data):.2f}")
        print(f"Fichier de sortie: {filename}")
        
    else:
        print("Aucune donnée à sauvegarder.")

if __name__ == "__main__":
    main()