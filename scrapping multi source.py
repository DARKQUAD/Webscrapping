import yaml
import requests
import time
import json
import csv
import logging
import re
import pandas as pd
from pathlib import Path
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Any, Optional
from bs4 import BeautifulSoup

# Configuration YAML intégrée
CONFIG_YAML = """
sources:
  books:
    url: "https://books.toscrape.com/"
    plugin: "books_plugin"
    enabled: true
    max_pages: 2
    
  quotes:
    url: "http://quotes.toscrape.com/"
    plugin: "quotes_plugin"
    enabled: true
    max_pages: 2
    
  jobs:
    url: "https://realpython.github.io/fake-jobs/"
    plugin: "jobs_plugin"
    enabled: true
    max_pages: 2

output:
  format: "json"
  unified_schema: true
  output_dir: "./outputs"
"""

class BaseScraperPlugin(ABC):
    """Classe de base pour tous les plugins de scraping"""
    
    def __init__(self, base_url: str, config: Dict[str, Any] = None):
        self.base_url = base_url
        self.config = config or {}
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self.logger = logging.getLogger(self.__class__.__name__)
        
    @abstractmethod
    def scrape(self) -> List[Dict[str, Any]]:
        """Méthode principale de scraping à implémenter"""
        pass
    
    @abstractmethod
    def normalize_data(self, raw_data: List[Dict]) -> List[Dict]:
        """Normalise les données dans un format unifié"""
        pass
    
    def fetch_page(self, url: str) -> Optional[BeautifulSoup]:
        """Récupère et parse une page web"""
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            return BeautifulSoup(response.content, 'html.parser')
        except Exception as e:
            self.logger.error(f"Erreur lors du fetch de {url}: {e}")
            return None

class BooksScraperPlugin(BaseScraperPlugin):
    
    def scrape(self) -> List[Dict[str, Any]]:
        books = []
        max_pages = self.config.get('max_pages', 1)
        
        for page_num in range(1, max_pages + 1):
            url = f"{self.base_url}catalogue/page-{page_num}.html"
            soup = self.fetch_page(url)
            
            if not soup:
                continue
                
            book_elements = soup.select('article.product_pod')
            
            for book_elem in book_elements:
                book = self._extract_book_data(book_elem)
                if book:
                    books.append(book)
                    
            self.logger.info(f"Page {page_num} traitée - {len(book_elements)} livres")
            
        return books
    
    def _extract_book_data(self, book_elem) -> Dict[str, Any]:
        try:
            title = book_elem.select_one('h3 a')['title']
            price_text = book_elem.select_one('p.price_color').text
            price = float(re.sub(r'[^\d.]', '', price_text))
            availability = book_elem.select_one('p.instock').text.strip()
            rating = book_elem.select_one('p.star-rating')['class'][1]
            
            return {
                'title': title,
                'price': price,
                'availability': availability,
                'rating': rating,
                'source': 'books.toscrape.com'
            }
        except Exception as e:
            self.logger.warning(f"Erreur extraction livre: {e}")
            return {}
    
    def normalize_data(self, raw_data: List[Dict]) -> List[Dict]:
        normalized = []
        for book in raw_data:
            if book:
                normalized.append({
                    'id': f"book_{hash(book['title']) % 1000000}",
                    'type': 'book',
                    'title': book['title'],
                    'price': book['price'],
                    'availability': book['availability'],
                    'rating': book['rating'],
                    'source': book['source'],
                    'timestamp': pd.Timestamp.now().isoformat()
                })
        return normalized

class QuotesScraperPlugin(BaseScraperPlugin):
    
    def scrape(self) -> List[Dict[str, Any]]:
        quotes = []
        max_pages = self.config.get('max_pages', 1)
        page_num = 1
        
        while True:
            url = f"{self.base_url}?page={page_num}" if page_num > 1 else self.base_url
            soup = self.fetch_page(url)
            
            if not soup:
                break
                
            quote_elements = soup.select('div.quote')
            
            for quote_elem in quote_elements:
                quote = self._extract_quote_data(quote_elem)
                if quote:
                    quotes.append(quote)
            
            # Vérifier s'il y a une page suivante
            next_button = soup.select_one('li.next a')
            if not next_button or page_num >= max_pages:
                break
                
            page_num += 1
                
        return quotes
    
    def _extract_quote_data(self, quote_elem) -> Dict[str, Any]:
        try:
            text = quote_elem.select_one('span.text').text.strip('“”')
            author = quote_elem.select_one('small.author').text
            tags = [tag.text for tag in quote_elem.select('a.tag')]
            
            return {
                'text': text,
                'author': author,
                'tags': tags,
                'source': 'quotes.toscrape.com'
            }
        except Exception as e:
            self.logger.warning(f"Erreur extraction citation: {e}")
            return {}
    
    def normalize_data(self, raw_data: List[Dict]) -> List[Dict]:
        normalized = []
        for quote in raw_data:
            if quote:
                normalized.append({
                    'id': f"quote_{hash(quote['text']) % 1000000}",
                    'type': 'quote',
                    'content': quote['text'],
                    'author': quote['author'],
                    'tags': ', '.join(quote['tags']),
                    'source': quote['source'],
                    'timestamp': pd.Timestamp.now().isoformat()
                })
        return normalized

class JobsScraperPlugin(BaseScraperPlugin):
    
    def scrape(self) -> List[Dict[str, Any]]:
        jobs = []
        max_pages = self.config.get('max_pages', 1)
        
        for page_num in range(1, max_pages + 1):
            url = f"{self.base_url}?page={page_num}" if page_num > 1 else self.base_url
            soup = self.fetch_page(url)
            
            if not soup:
                continue
                
            job_elements = soup.select('div.card')
            
            for job_elem in job_elements:
                job = self._extract_job_data(job_elem)
                if job:
                    jobs.append(job)
                    
            self.logger.info(f"Page {page_num} traitée - {len(job_elements)} emplois")
            
        return jobs
    
    def _extract_job_data(self, job_elem) -> Dict[str, Any]:
        try:
            title = job_elem.select_one('h2.title').text.strip()
            company = job_elem.select_one('h3.company').text.strip()
            location = job_elem.select_one('p.location').text.strip()
            date_elem = job_elem.select_one('time')
            date = date_elem.text.strip() if date_elem else "Inconnu"
            
            # Extraire le lien de postulation
            apply_link = job_elem.select_one('a[href*="realpython"]')
            apply_url = apply_link['href'] if apply_link else None
            
            return {
                'title': title,
                'company': company,
                'location': location,
                'date_posted': date,
                'apply_url': apply_url,
                'source': 'realpython.github.io/fake-jobs'
            }
        except Exception as e:
            self.logger.warning(f"Erreur extraction emploi: {e}")
            return {}
    
    def normalize_data(self, raw_data: List[Dict]) -> List[Dict]:
        normalized = []
        for job in raw_data:
            if job:
                normalized.append({
                    'id': f"job_{hash(job['title'] + job['company']) % 1000000}",
                    'type': 'job',
                    'title': job['title'],
                    'company': job['company'],
                    'location': job['location'],
                    'date_posted': job['date_posted'],
                    'apply_url': job['apply_url'],
                    'source': job['source'],
                    'timestamp': pd.Timestamp.now().isoformat()
                })
        return normalized

class DataUnifier:
    """Classe pour unifier et exporter les données"""
    
    def __init__(self, output_config: Dict[str, Any]):
        self.output_config = output_config
        self.output_dir = Path(output_config.get('output_dir', './outputs'))
        self.output_dir.mkdir(exist_ok=True)
        self.logger = logging.getLogger(__name__)
    
    def unify_data(self, all_results: Dict[str, Dict]) -> List[Dict[str, Any]]:
        """Unifie toutes les données dans un format commun"""
        unified_data = []
        
        for source_name, results in all_results.items():
            normalized_data = results.get('normalized', [])
            
            for item in normalized_data:
                # Ajouter des métadonnées communes
                item['source_name'] = source_name
                item['collection_timestamp'] = pd.Timestamp.now().isoformat()
                
                unified_data.append(item)
        
        self.logger.info(f"Données unifiées: {len(unified_data)} items")
        return unified_data
    
    def export_data(self, unified_data: List[Dict[str, Any]], format_type: str = None):
        """Exporte les données dans le format spécifié"""
        format_type = format_type or self.output_config.get('format', 'json')
        
        if format_type == 'json':
            self._export_json(unified_data)
        elif format_type == 'csv':
            self._export_csv(unified_data)
        elif format_type == 'parquet':
            self._export_parquet(unified_data)
        else:
            raise ValueError(f"Format non supporté: {format_type}")
    
    def _export_json(self, data: List[Dict[str, Any]]):
        """Export en JSON"""
        output_file = self.output_dir / 'unified_data.json'
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Données exportées en JSON: {output_file}")
    
    def _export_csv(self, data: List[Dict[str, Any]]):
        """Export en CSV"""
        if not data:
            return
            
        output_file = self.output_dir / 'unified_data.csv'
        
        # Extraire tous les champs possibles
        fieldnames = set()
        for item in data:
            fieldnames.update(item.keys())
        
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=sorted(fieldnames))
            writer.writeheader()
            writer.writerows(data)
        
        self.logger.info(f"Données exportées en CSV: {output_file}")
    
    def _export_parquet(self, data: List[Dict[str, Any]]):
        """Export en Parquet"""
        if not data:
            return
            
        output_file = self.output_dir / 'unified_data.parquet'
        
        df = pd.DataFrame(data)
        df.to_parquet(output_file, index=False)
        
        self.logger.info(f"Données exportées en Parquet: {output_file}")
    
    def export_by_source(self, all_results: Dict[str, Dict]):
        """Exporte les données par source"""
        for source_name, results in all_results.items():
            normalized_data = results.get('normalized', [])
            
            if normalized_data:
                source_file = self.output_dir / f"{source_name}_data.json"
                with open(source_file, 'w', encoding='utf-8') as f:
                    json.dump(normalized_data, f, indent=2, ensure_ascii=False)
                
                self.logger.info(f"Données {source_name} exportées: {source_file}")

class ScraperManager:
    """Gestionnaire principal du système de scraping"""
    
    def __init__(self, config_data: Dict[str, Any]):
        self.config = config_data
        self.plugins = {}
        self.results = {}
        self.performance_data = {}
        
        # Configuration du logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
    
    def load_plugins(self):
        """Charge dynamiquement les plugins depuis la configuration"""
        plugin_classes = {
            'books_plugin': BooksScraperPlugin,
            'quotes_plugin': QuotesScraperPlugin,
            'jobs_plugin': JobsScraperPlugin
        }
        
        for source_name, source_config in self.config['sources'].items():
            if not source_config.get('enabled', True):
                continue
                
            plugin_name = source_config['plugin']
            plugin_class = plugin_classes.get(plugin_name)
            
            if plugin_class:
                self.plugins[source_name] = plugin_class(
                    base_url=source_config['url'],
                    config=source_config
                )
                self.logger.info(f"Plugin chargé: {source_name}")
            else:
                self.logger.error(f"Plugin non trouvé: {plugin_name}")
    
    def scrape_sequential(self) -> Dict[str, List[Dict]]:
        """Exécution séquentielle du scraping"""
        self.logger.info("Début du scraping séquentiel")
        start_time = time.time()
        
        for source_name, plugin in self.plugins.items():
            try:
                source_start = time.time()
                self.logger.info(f"Scraping de {source_name}...")
                
                raw_data = plugin.scrape()
                normalized_data = plugin.normalize_data(raw_data)
                
                self.results[source_name] = {
                    'raw': raw_data,
                    'normalized': normalized_data
                }
                
                source_duration = time.time() - source_start
                self.performance_data[source_name] = {
                    'duration': source_duration,
                    'items_count': len(normalized_data),
                    'status': 'success'
                }
                
                self.logger.info(f"{source_name}: {len(normalized_data)} items en {source_duration:.2f}s")
                
            except Exception as e:
                self.logger.error(f"Erreur scraping {source_name}: {e}")
                self.performance_data[source_name] = {
                    'duration': 0,
                    'items_count': 0,
                    'status': 'error',
                    'error': str(e)
                }
        
        total_duration = time.time() - start_time
        self.performance_data['total'] = {
            'duration': total_duration,
            'sources_count': len(self.plugins)
        }
        
        return self.results
    
    def scrape_parallel(self) -> Dict[str, List[Dict]]:
        """Exécution parallèle du scraping"""
        self.logger.info("Début du scraping parallèle")
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=len(self.plugins)) as executor:
            future_to_source = {
                executor.submit(self._scrape_single_source, source_name, plugin): source_name
                for source_name, plugin in self.plugins.items()
            }
            
            for future in as_completed(future_to_source):
                source_name = future_to_source[future]
                try:
                    result = future.result()
                    self.results[source_name] = result
                except Exception as e:
                    self.logger.error(f"Erreur scraping {source_name}: {e}")
        
        total_duration = time.time() - start_time
        self.performance_data['total'] = {
            'duration': total_duration,
            'sources_count': len(self.plugins)
        }
        
        return self.results
    
    def _scrape_single_source(self, source_name: str, plugin):
        """Scrape une source unique (pour exécution parallèle)"""
        source_start = time.time()
        self.logger.info(f"Scraping de {source_name}...")
        
        try:
            raw_data = plugin.scrape()
            normalized_data = plugin.normalize_data(raw_data)
            
            source_duration = time.time() - source_start
            self.performance_data[source_name] = {
                'duration': source_duration,
                'items_count': len(normalized_data),
                'status': 'success'
            }
            
            self.logger.info(f"{source_name}: {len(normalized_data)} items en {source_duration:.2f}s")
            
            return {
                'raw': raw_data,
                'normalized': normalized_data
            }
        except Exception as e:
            self.logger.error(f"Erreur scraping {source_name}: {e}")
            self.performance_data[source_name] = {
                'duration': 0,
                'items_count': 0,
                'status': 'error',
                'error': str(e)
            }
            return {'raw': [], 'normalized': []}
    
    def get_performance_report(self) -> Dict[str, Any]:
        """Génère un rapport de performance"""
        return self.performance_data

def main():
    """Fonction principale"""
    
    # Chargement de la configuration
    config = yaml.safe_load(CONFIG_YAML)
    
    # Initialisation
    manager = ScraperManager(config)
    manager.load_plugins()
    
    unifier = DataUnifier(config.get('output', {}))
    
    print("=== SYSTÈME DE SCRAPING MULTI-SOURCES ===")
    print(f"Sources chargées: {list(manager.plugins.keys())}")
    
    # Test des performances séquentielles vs parallèles
    print("\n1. SCRAPING SÉQUENTIEL")
    start_time = time.time()
    sequential_results = manager.scrape_sequential()
    sequential_duration = time.time() - start_time
    
    # Réinitialiser pour le test parallèle
    manager.results = {}
    manager.performance_data = {}
    
    print(f"\n2. SCRAPING PARALLÈLE")
    start_time = time.time()
    parallel_results = manager.scrape_parallel()
    parallel_duration = time.time() - start_time
    
    # Rapport de performance
    print("\n=== RAPPORT DE PERFORMANCE ===")
    print(f"Durée séquentielle: {sequential_duration:.2f}s")
    print(f"Durée parallèle: {parallel_duration:.2f}s")
    
    if parallel_duration > 0:
        improvement = sequential_duration / parallel_duration
        print(f"Amélioration: {improvement:.2f}x")
    
    performance_data = manager.get_performance_report()
    for source, metrics in performance_data.items():
        if source != 'total':
            status_icon = "✅" if metrics.get('status') == 'success' else "❌"
            print(f"{status_icon} {source}: {metrics.get('items_count', 0)} items, {metrics.get('duration', 0):.2f}s")
    
    # Unification et export des données
    print("\n=== UNIFICATION DES DONNÉES ===")
    unified_data = unifier.unify_data(sequential_results)
    
    # Export dans différents formats
    unifier.export_data(unified_data, 'json')
    unifier.export_data(unified_data, 'csv')
    
    # Export par source
    unifier.export_by_source(sequential_results)
    
    print(f"\nTotal données collectées: {len(unified_data)} items")
    print("Export terminé!")
    
    # Aperçu des données
    print("\n=== APERÇU DES DONNÉES ===")
    for source_name, results in sequential_results.items():
        normalized_count = len(results.get('normalized', []))
        raw_count = len(results.get('raw', []))
        print(f"{source_name}: {raw_count} données brutes → {normalized_count} données normalisées")

if __name__ == "__main__":
    main()