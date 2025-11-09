import requests
from bs4 import BeautifulSoup
import json
from urllib.parse import urljoin, urlparse
import time
from collections import defaultdict
import re

class BooksToScrapeAnalyzer:
    def __init__(self, base_url="https://books.toscrape.com/"):
        self.base_url = base_url
        self.session = requests.Session()
        self.categories_tree = {}
        self.books_data = {}
        
    def get_soup(self, url):
        """Récupère et parse une page HTML"""
        try:
            response = self.session.get(url)
            response.raise_for_status()
            return BeautifulSoup(response.text, 'html.parser')
        except requests.RequestException as e:
            print(f"Erreur lors de l'accès à {url}: {e}")
            return None
    
    def extract_categories_tree(self):
        """Extrait l'arborescence complète des catégories"""
        soup = self.get_soup(self.base_url)
        if not soup:
            return {}
        
        # Trouver la sidebar avec les catégories
        sidebar = soup.find('div', class_='side_categories')
        if not sidebar:
            return {}
        
        return self._parse_category_tree(sidebar.find('ul').find('li').find('ul'))
    
    def _parse_category_tree(self, ul_element, parent_path=""):
        """Parse récursivement l'arborescence des catégories"""
        categories = {}
        
        for li in ul_element.find_all('li', recursive=False):
            link = li.find('a')
            if link:
                category_name = link.text.strip()
                category_url = urljoin(self.base_url, link['href'])
                category_path = f"{parent_path}/{category_name}" if parent_path else category_name
                
                # Nettoyer le chemin
                category_path = category_path.replace('\\', '/').replace('//', '/')
                
                # Vérifier s'il y a des sous-catégories
                sub_ul = li.find('ul')
                sub_categories = {}
                if sub_ul:
                    sub_categories = self._parse_category_tree(sub_ul, category_path)
                
                categories[category_name] = {
                    'path': category_path,
                    'url': category_url,
                    'sub_categories': sub_categories
                }
        
        return categories
    
    def get_all_category_books(self, category_url):
        """Récupère tous les livres d'une catégorie (gère la pagination)"""
        all_books = []
        current_url = category_url
        
        while current_url:
            soup = self.get_soup(current_url)
            if not soup:
                break
            
            # Extraire les livres de la page courante
            books = self._extract_books_from_page(soup)
            all_books.extend(books)
            
            # Vérifier s'il y a une page suivante
            next_button = soup.find('li', class_='next')
            if next_button:
                next_link = next_button.find('a')
                if next_link:
                    current_url = urljoin(current_url, next_link['href'])
                else:
                    current_url = None
            else:
                current_url = None
            
            time.sleep(0.5)  # Respect du site
        
        return all_books
    
    def _extract_books_from_page(self, soup):
        """Extrait les informations des livres d'une page"""
        books = []
        book_elements = soup.find_all('article', class_='product_pod')
        
        for book in book_elements:
            book_info = self._extract_book_info(book)
            if book_info:
                books.append(book_info)
        
        return books
    
    def _extract_book_info(self, book_element):
        """Extrait les informations détaillées d'un livre"""
        try:
            title = book_element.find('h3').find('a')['title']
            price_text = book_element.find('p', class_='price_color').text
            price = float(price_text.replace('£', '').strip())
            
            # Lien vers la page détaillée pour plus d'informations
            book_url = book_element.find('h3').find('a')['href']
            full_book_url = urljoin(self.base_url, book_url)
            
            # Récupérer les détails complets
            detailed_info = self._get_detailed_book_info(full_book_url)
            
            return {
                'title': title,
                'price': price,
                'url': full_book_url,
                **detailed_info
            }
            
        except (AttributeError, ValueError, TypeError) as e:
            print(f"Erreur lors de l'extraction des infos livre: {e}")
            return None
    
    def _get_detailed_book_info(self, book_url):
        """Récupère les informations détaillées d'un livre"""
        soup = self.get_soup(book_url)
        if not soup:
            return {}
        
        try:
            info = {}
            
            # Description
            description_element = soup.find('div', id='product_description')
            if description_element:
                next_sibling = description_element.find_next_sibling('p')
                if next_sibling:
                    info['description'] = next_sibling.text.strip()
            
            # Catégorie
            breadcrumb = soup.find('ul', class_='breadcrumb')
            if breadcrumb:
                category_links = breadcrumb.find_all('a')
                if len(category_links) >= 3:  # Home > Category > Book
                    info['category'] = category_links[2].text.strip()
            
            # Disponibilité
            availability = soup.find('p', class_='instock')
            if availability:
                availability_text = availability.text.strip()
                stock_match = re.search(r'(\d+)', availability_text)
                info['stock'] = int(stock_match.group(1)) if stock_match else 0
            
            # Note
            star_rating = soup.find('p', class_='star-rating')
            if star_rating:
                rating_classes = star_rating.get('class', [])
                rating_class = [cls for cls in rating_classes if cls != 'star-rating'][0]
                rating_map = {
                    'One': 1, 'Two': 2, 'Three': 3, 
                    'Four': 4, 'Five': 5
                }
                info['rating'] = rating_map.get(rating_class, 0)
            
            return info
            
        except Exception as e:
            print(f"Erreur lors de l'extraction des détails: {e}")
            return {}
    
    def analyze_categories(self):
        """Analyse complète de toutes les catégories"""
        print("Extraction de l'arborescence des catégories...")
        self.categories_tree = self.extract_categories_tree()
        
        print("Analyse des livres par catégorie...")
        self._analyze_all_categories(self.categories_tree)
        
        return self.books_data
    
    def _analyze_all_categories(self, categories_tree, parent_path=""):
        """Analyse récursive de toutes les catégories"""
        for category_name, category_info in categories_tree.items():
            current_path = category_info['path']
            print(f"Analyse de la catégorie: {current_path}")
            
            # Analyser la catégorie courante
            books = self.get_all_category_books(category_info['url'])
            
            if books:
                stats = self._calculate_category_stats(books)
                self.books_data[current_path] = {
                    'name': category_name,
                    'path': current_path,
                    'url': category_info['url'],
                    'book_count': len(books),
                    'books': books,
                    'stats': stats
                }
            
            # Analyser les sous-catégories récursivement
            if category_info['sub_categories']:
                self._analyze_all_categories(category_info['sub_categories'], current_path)
    
    def _calculate_category_stats(self, books):
        """Calcule les statistiques d'une catégorie"""
        if not books:
            return {
                'average_price': 0,
                'min_price': 0,
                'max_price': 0,
                'total_books': 0
            }
        
        prices = [book['price'] for book in books if 'price' in book]
        ratings = [book.get('rating', 0) for book in books]
        
        # Calcul de la moyenne pondérée par les notes
        weighted_sum = sum(price * (rating + 1) for price, rating in zip(prices, ratings))
        total_weight = sum(rating + 1 for rating in ratings)
        
        return {
            'average_price': round(sum(prices) / len(prices), 2),
            'weighted_average_price': round(weighted_sum / total_weight, 2) if total_weight > 0 else 0,
            'min_price': round(min(prices), 2),
            'max_price': round(max(prices), 2),
            'total_books': len(books)
        }
    
    def generate_rankings(self):
        """Génère les classements des catégories"""
        if not self.books_data:
            return {}
        
        # Classement par nombre de livres
        by_count = sorted(
            self.books_data.items(),
            key=lambda x: x[1]['book_count'],
            reverse=True
        )
        
        # Classement par prix moyen
        by_avg_price = sorted(
            self.books_data.items(),
            key=lambda x: x[1]['stats']['average_price'],
            reverse=True
        )
        
        # Classement par prix moyen pondéré
        by_weighted_avg_price = sorted(
            self.books_data.items(),
            key=lambda x: x[1]['stats']['weighted_average_price'],
            reverse=True
        )
        
        return {
            'by_book_count': [
                {
                    'category': category,
                    'book_count': data['book_count'],
                    'path': data['path']
                }
                for category, data in by_count
            ],
            'by_average_price': [
                {
                    'category': category,
                    'average_price': data['stats']['average_price'],
                    'path': data['path']
                }
                for category, data in by_avg_price
            ],
            'by_weighted_average_price': [
                {
                    'category': category,
                    'weighted_average_price': data['stats']['weighted_average_price'],
                    'path': data['path']
                }
                for category, data in by_weighted_avg_price
            ]
        }
    
    def detect_underrepresented_categories(self, threshold=5):
        """Détecte les catégories sous-représentées"""
        underrepresented = []
        
        for category_path, data in self.books_data.items():
            if data['book_count'] <= threshold:
                underrepresented.append({
                    'category': category_path,
                    'book_count': data['book_count'],
                    'stats': data['stats']
                })
        
        return sorted(underrepresented, key=lambda x: x['book_count'])
    
    def full_text_search(self, query):
        """Implémente une recherche full-text dans les livres"""
        results = []
        query_lower = query.lower()
        
        for category_path, category_data in self.books_data.items():
            for book in category_data['books']:
                # Recherche dans le titre et la description
                title_match = query_lower in book.get('title', '').lower()
                description_match = query_lower in book.get('description', '').lower() if book.get('description') else False
                
                if title_match or description_match:
                    results.append({
                        'category': category_path,
                        'book': book['title'],
                        'price': book['price'],
                        'url': book['url'],
                        'match_type': 'title' if title_match else 'description'
                    })
        
        return results
    
    def export_to_json(self, filename='books_analysis.json'):
        """Exporte les données en format JSON nested"""
        export_data = {
            'categories_tree': self.categories_tree,
            'books_data': self.books_data,
            'rankings': self.generate_rankings(),
            'underrepresented_categories': self.detect_underrepresented_categories(),
            'metadata': {
                'total_categories': len(self.books_data),
                'total_books': sum(data['book_count'] for data in self.books_data.values()),
                'analysis_date': time.strftime('%Y-%m-%d %H:%M:%S')
            }
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        print(f"Données exportées vers {filename}")
        return export_data

def main():
    """Fonction principale"""
    analyzer = BooksToScrapeAnalyzer()
    
    # Analyse complète
    print("Début de l'analyse...")
    analyzer.analyze_categories()
    
    # Génération des classements
    rankings = analyzer.generate_rankings()
    
    print("\n" + "="*50)
    print("CLASSEMENT PAR NOMBRE DE LIVRES")
    print("="*50)
    for i, rank in enumerate(rankings['by_book_count'][:10], 1):
        print(f"{i:2d}. {rank['category']:40} {rank['book_count']:3d} livres")
    
    print("\n" + "="*50)
    print("CLASSEMENT PAR PRIX MOYEN")
    print("="*50)
    for i, rank in enumerate(rankings['by_average_price'][:10], 1):
        print(f"{i:2d}. {rank['category']:40} £{rank['average_price']:.2f}")
    
    # Catégories sous-représentées
    underrepresented = analyzer.detect_underrepresented_categories()
    print("\n" + "="*50)
    print("CATÉGORIES SOUS-REPRÉSENTÉES (≤ 5 livres)")
    print("="*50)
    for cat in underrepresented:
        print(f"- {cat['category']}: {cat['book_count']} livre(s)")
    
    # Recherche full-text exemple
    print("\n" + "="*50)
    print("RECHERCHE FULL-TEXT (exemple: 'python')")
    print("="*50)
    search_results = analyzer.full_text_search('python')
    for result in search_results[:5]:
        print(f"- {result['book']} (dans {result['category']})")
    
    # Export JSON
    analyzer.export_to_json()
    
    print(f"\nAnalyse terminée! Données exportées.")
    print(f"Total catégories analysées: {len(analyzer.books_data)}")
    print(f"Total livres analysés: {sum(data['book_count'] for data in analyzer.books_data.values())}")

if __name__ == "__main__":
    main()