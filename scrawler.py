import requests
from bs4 import BeautifulSoup
import time
import logging
import json
import os
from datetime import datetime, timedelta
import threading
from urllib.parse import urljoin, urlparse
import random
from dataclasses import dataclass
from typing import Optional, Dict, List, Any
import signal
import sys

@dataclass
class ScrapingStats:
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_books: int = 0
    start_time: Optional[datetime] = None
    last_request_time: Optional[datetime] = None
    
    def get_success_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return (self.successful_requests / self.total_requests) * 100
    
    def get_requests_per_minute(self) -> float:
        if not self.start_time or self.total_requests == 0:
            return 0.0
        elapsed = (datetime.now() - self.start_time).total_seconds() / 60
        return self.total_requests / elapsed

class ResilientScraper:
    def __init__(self, base_url="http://books.toscrape.com/"):
        self.base_url = base_url
        self.session = requests.Session()
        self.stats = ScrapingStats()
        self.progress_file = "scraping_progress.json"
        self.books_file = "scraped_books.json"
        self.setup_logging()
        self.setup_signal_handlers()
        
        # Configuration adaptative
        self.config = {
            'max_retries': 5,
            'base_timeout': 10,
            'max_timeout': 60,
            'base_delay': 1,
            'max_delay': 30,
            'consecutive_failures': 0,
            'max_consecutive_failures': 10,
            'requests_per_minute_limit': 60,
            'adaptive_timeout_factor': 1.5,
            'blocked_threshold': 5
        }
        
        self.is_running = True
        self.last_request_time = None
        
    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('scraper.log', encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
        
    def setup_signal_handlers(self):
        def signal_handler(sig, frame):
            self.logger.info("Interruption détectée, sauvegarde de la progression...")
            self.is_running = False
            self.save_progress()
            sys.exit(0)
            
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def adaptive_delay(self):
        """Limitation automatique du débit avec délai adaptatif"""
        if self.last_request_time:
            elapsed = (datetime.now() - self.last_request_time).total_seconds()
            min_delay = 60 / self.config['requests_per_minute_limit']
            
            if elapsed < min_delay:
                sleep_time = min_delay - elapsed
                time.sleep(sleep_time)
        
        self.last_request_time = datetime.now()
    
    def calculate_timeout(self) -> float:
        """Timeout adaptatif basé sur les échecs récents"""
        base_timeout = self.config['base_timeout']
        timeout = base_timeout * (self.config['adaptive_timeout_factor'] ** 
                                min(self.config['consecutive_failures'], 5))
        return min(timeout, self.config['max_timeout'])
    
    def calculate_retry_delay(self, retry_count: int) -> float:
        """Délai exponentiel avec jitter pour les retry"""
        delay = min(self.config['base_delay'] * (2 ** retry_count), 
                   self.config['max_delay'])
        return delay * (0.5 + random.random())
    
    def is_blocked_response(self, response: requests.Response) -> bool:
        """Détection de blocage IP"""
        if response.status_code in [403, 429]:
            return True
        
        # Vérification du contenu pour détecter les pages de blocage
        blocked_indicators = [
            "access denied", "blocked", "bot detected", 
            "cloudflare", "captcha", "too many requests"
        ]
        
        content_lower = response.text.lower()
        return any(indicator in content_lower for indicator in blocked_indicators)
    
    def smart_request(self, url: str, method: str = 'GET', **kwargs) -> Optional[requests.Response]:
        """Système de requête intelligent avec retry et gestion d'erreurs"""
        self.adaptive_delay()
        
        for retry in range(self.config['max_retries'] + 1):
            try:
                timeout = self.calculate_timeout()
                self.stats.total_requests += 1
                self.stats.last_request_time = datetime.now()
                
                response = self.session.request(
                    method, 
                    url, 
                    timeout=timeout,
                    **kwargs
                )
                
                self.config['consecutive_failures'] = 0
                
                if self.is_blocked_response(response):
                    self.logger.warning(f"Blocage IP détecté sur {url}")
                    self.handle_blocked_situation()
                    continue
                
                if response.status_code == 200:
                    self.stats.successful_requests += 1
                    return response
                else:
                    self.logger.warning(f"Statut {response.status_code} pour {url}")
                    raise requests.RequestException(f"Statut {response.status_code}")
                    
            except requests.exceptions.Timeout:
                self.logger.warning(f"Timeout (retry {retry + 1}/{self.config['max_retries']}) pour {url}")
                self.config['consecutive_failures'] += 1
                
            except requests.exceptions.RequestException as e:
                self.logger.warning(f"Erreur réseau (retry {retry + 1}/{self.config['max_retries']}): {e}")
                self.config['consecutive_failures'] += 1
                
            except Exception as e:
                self.logger.error(f"Erreur inattendue: {e}")
                self.config['consecutive_failures'] += 1
            
            # Délai avant retry
            if retry < self.config['max_retries']:
                delay = self.calculate_retry_delay(retry)
                self.logger.info(f"Attente de {delay:.2f}s avant retry...")
                time.sleep(delay)
        
        self.stats.failed_requests += 1
        self.logger.error(f"Échec après {self.config['max_retries']} tentatives pour {url}")
        return None
    
    def handle_blocked_situation(self):
        """Gestion des situations de blocage"""
        self.logger.warning("Suspicion de blocage IP - augmentation des délais")
        
        # Augmentation des délais
        self.config['base_delay'] = min(self.config['base_delay'] * 2, 60)
        self.config['requests_per_minute_limit'] = max(
            self.config['requests_per_minute_limit'] // 2, 10
        )
        
        # Pause prolongée
        pause_time = min(300, self.config['base_delay'] * 10)  # Max 5 minutes
        self.logger.info(f"Pause de {pause_time}s pour éviter le blocage...")
        time.sleep(pause_time)
    
    def save_progress(self):
        """Sauvegarde automatique de la progression"""
        progress_data = {
            'last_update': datetime.now().isoformat(),
            'stats': {
                'total_requests': self.stats.total_requests,
                'successful_requests': self.stats.successful_requests,
                'failed_requests': self.stats.failed_requests,
                'total_books': self.stats.total_books
            },
            'config': self.config
        }
        
        try:
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(progress_data, f, indent=2, ensure_ascii=False)
            self.logger.info("Progression sauvegardée")
        except Exception as e:
            self.logger.error(f"Erreur sauvegarde progression: {e}")
    
    def load_progress(self) -> bool:
        """Reprise sur interruption"""
        try:
            if os.path.exists(self.progress_file):
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    progress_data = json.load(f)
                
                # Reconstruction des statistiques
                self.stats.total_requests = progress_data['stats']['total_requests']
                self.stats.successful_requests = progress_data['stats']['successful_requests']
                self.stats.failed_requests = progress_data['stats']['failed_requests']
                self.stats.total_books = progress_data['stats']['total_books']
                
                # Restauration configuration
                self.config.update(progress_data['config'])
                
                self.logger.info("Progression précédente chargée")
                return True
        except Exception as e:
            self.logger.error(f"Erreur chargement progression: {e}")
        
        return False
    
    def load_books_data(self) -> List[Dict]:
        """Chargement des livres déjà scrapés"""
        try:
            if os.path.exists(self.books_file):
                with open(self.books_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            self.logger.error(f"Erreur chargement livres: {e}")
        
        return []
    
    def save_books_data(self, books: List[Dict]):
        """Sauvegarde incrémentale des livres"""
        try:
            with open(self.books_file, 'w', encoding='utf-8') as f:
                json.dump(books, f, indent=2, ensure_ascii=False, default=str)
        except Exception as e:
            self.logger.error(f"Erreur sauvegarde livres: {e}")
    
    def get_page_categories(self) -> List[str]:
        """Récupération des catégories de livres"""
        response = self.smart_request(self.base_url)
        if not response:
            return []
        
        soup = BeautifulSoup(response.text, 'html.parser')
        categories = []
        
        category_nav = soup.find('ul', class_='nav-list')
        if category_nav:
            category_links = category_nav.find_all('a')
            for link in category_links:
                if 'catalogue/category/books' in link.get('href', ''):
                    category_url = urljoin(self.base_url, link['href'])
                    categories.append(category_url)
        
        return categories
    
    def scrape_book_page(self, book_url: str) -> Optional[Dict[str, Any]]:
        """Scraping d'une page livre individuelle"""
        response = self.smart_request(book_url)
        if not response:
            return None
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        try:
            book_data = {
                'url': book_url,
                'scraped_at': datetime.now().isoformat(),
                'title': self.get_text(soup, 'h1'),
                'price': self.get_text(soup, 'p', 'price_color'),
                'availability': self.get_text(soup, 'p', 'availability'),
                'description': self.get_text(soup, 'meta', attrs={'name': 'description'}, content_attr='content'),
                'upc': self.get_table_data(soup, 'UPC'),
                'product_type': self.get_table_data(soup, 'Product Type'),
                'price_excl_tax': self.get_table_data(soup, 'Price (excl. tax)'),
                'price_incl_tax': self.get_table_data(soup, 'Price (incl. tax)'),
                'tax': self.get_table_data(soup, 'Tax'),
                'availability_stock': self.get_table_data(soup, 'Availability'),
                'number_of_reviews': self.get_table_data(soup, 'Number of reviews')
            }
            
            # Nettoyage des données
            book_data = {k: v for k, v in book_data.items() if v is not None}
            
            self.logger.info(f"Livre scrapé: {book_data.get('title', 'Unknown')}")
            return book_data
            
        except Exception as e:
            self.logger.error(f"Erreur parsing livre {book_url}: {e}")
            return None
    
    def get_text(self, soup: BeautifulSoup, tag: str, class_name: str = None, 
                attrs: Dict = None, content_attr: str = None) -> Optional[str]:
        """Extraction de texte avec gestion d'erreurs"""
        try:
            element = soup.find(tag, class_=class_name, attrs=attrs)
            if element:
                if content_attr and element.has_attr(content_attr):
                    return element[content_attr].strip()
                return element.get_text(strip=True)
        except Exception:
            pass
        return None
    
    def get_table_data(self, soup: BeautifulSoup, header: str) -> Optional[str]:
        """Extraction de données de table"""
        try:
            table = soup.find('table', class_='table-striped')
            if table:
                rows = table.find_all('tr')
                for row in rows:
                    header_cell = row.find('th')
                    if header_cell and header in header_cell.get_text():
                        data_cell = row.find('td')
                        if data_cell:
                            return data_cell.get_text(strip=True)
        except Exception:
            pass
        return None
    
    def scrape_category(self, category_url: str, existing_books: List[Dict]) -> List[Dict]:
        """Scraping d'une catégorie complète avec pagination"""
        books = []
        current_url = category_url
        
        while current_url and self.is_running:
            response = self.smart_request(current_url)
            if not response:
                break
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Extraction des liens de livres
            book_links = []
            for link in soup.select('h3 a'):
                book_url = urljoin(current_url, link['href'])
                # Vérification si le livre existe déjà
                if not any(book.get('url') == book_url for book in existing_books):
                    book_links.append(book_url)
            
            # Scraping des livres de la page
            for book_url in book_links:
                if not self.is_running:
                    break
                    
                book_data = self.scrape_book_page(book_url)
                if book_data:
                    books.append(book_data)
                    self.stats.total_books += 1
                    
                    # Sauvegarde périodique
                    if len(books) % 5 == 0:
                        self.save_progress()
            
            # Gestion de la pagination
            next_button = soup.find('li', class_='next')
            if next_button:
                next_link = next_button.find('a')
                if next_link:
                    current_url = urljoin(current_url, next_link['href'])
                else:
                    current_url = None
            else:
                current_url = None
        
        return books
    
    def print_performance_report(self):
        """Rapport de performance temps réel"""
        success_rate = self.stats.get_success_rate()
        rpm = self.stats.get_requests_per_minute()
        
        print("\n" + "="*50)
        print("RAPPORT DE PERFORMANCE TEMPS RÉEL")
        print("="*50)
        print(f"Requêtes totales: {self.stats.total_requests}")
        print(f"Requêtes réussies: {self.stats.successful_requests}")
        print(f"Requêtes échouées: {self.stats.failed_requests}")
        print(f"Taux de succès: {success_rate:.1f}%")
        print(f"Livres scrapés: {self.stats.total_books}")
        print(f"Requêtes/minute: {rpm:.1f}")
        print(f"Échecs consécutifs: {self.config['consecutive_failures']}")
        print(f"Délai de base: {self.config['base_delay']}s")
        print(f"Timeout actuel: {self.calculate_timeout():.1f}s")
        print("="*50)
    
    def run_performance_monitor(self):
        """Thread de monitoring des performances"""
        while self.is_running:
            time.sleep(30)  # Rapport toutes les 30 secondes
            if self.is_running:
                self.print_performance_report()
    
    def run(self):
        """Lancement du scraper principal"""
        self.logger.info("Démarrage du scraper résilient")
        self.stats.start_time = datetime.now()
        
        # Reprise sur interruption
        progress_loaded = self.load_progress()
        existing_books = self.load_books_data()
        
        # Démarrage du monitoring
        monitor_thread = threading.Thread(target=self.run_performance_monitor, daemon=True)
        monitor_thread.start()
        
        try:
            # Récupération des catégories
            self.logger.info("Récupération des catégories...")
            categories = self.get_page_categories()
            self.logger.info(f"{len(categories)} catégories trouvées")
            
            all_books = existing_books.copy()
            
            # Scraping par catégorie
            for i, category_url in enumerate(categories, 1):
                if not self.is_running:
                    break
                    
                self.logger.info(f"Scraping catégorie {i}/{len(categories)}: {category_url}")
                
                category_books = self.scrape_category(category_url, all_books)
                all_books.extend(category_books)
                
                # Sauvegarde après chaque catégorie
                self.save_books_data(all_books)
                self.save_progress()
                
                self.logger.info(f"Catégorie {i} terminée - {len(category_books)} nouveaux livres")
                
                # Pause entre catégories
                if i < len(categories):
                    time.sleep(2)
            
            # Rapport final
            self.logger.info("Scraping terminé avec succès!")
            self.print_performance_report()
            
        except Exception as e:
            self.logger.error(f"Erreur critique: {e}")
        finally:
            self.is_running = False
            self.save_progress()

if __name__ == "__main__":
    scraper = ResilientScraper()
    scraper.run()