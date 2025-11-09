import pandas as pd
import numpy as np
import requests
from bs4 import BeautifulSoup
import re
import unicodedata
from datetime import datetime
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Tuple, Any
import logging
import time
from urllib.parse import urljoin
import warnings
warnings.filterwarnings('ignore')

class BookDataCleaner:
    def __init__(self):
        self.setup_logging()
        self.quality_metrics = {}
        
    def setup_logging(self):
        """Configure le système de logging"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('data_cleaning.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def scrape_books_data(self, base_url: str = "https://books.toscrape.com/", max_pages: int = 3) -> pd.DataFrame:
        """Collecte les données brutes depuis le site"""
        books_data = []
        
        for page in range(1, max_pages + 1):
            try:
                self.logger.info(f"Scraping page {page}/{max_pages}")
                
                if page == 1:
                    url = base_url
                else:
                    url = f"{base_url}catalogue/page-{page}.html"
                
                response = requests.get(url)
                response.raise_for_status()
                soup = BeautifulSoup(response.content, 'html.parser')
                
                books = soup.find_all('article', class_='product_pod')
                
                for i, book in enumerate(books):
                    self.logger.info(f"Processing book {i + 1}/{len(books)} on page {page}")
                    book_info = self.extract_book_info(book, base_url)
                    if book_info:
                        books_data.append(book_info)
                    time.sleep(0.1)  # Respectful scraping
                        
            except Exception as e:
                self.logger.error(f"Error on page {page}: {e}")
                continue
        
        self.logger.info(f"Total books scraped: {len(books_data)}")
        return pd.DataFrame(books_data)
    
    def extract_book_info(self, book: BeautifulSoup, base_url: str) -> Dict[str, Any]:
        """Extrait les informations d'un livre"""
        try:
            title = book.h3.a['title']
            price_text = book.find('p', class_='price_color').text
            availability = book.find('p', class_='instock availability').text.strip()
            rating = book.find('p', class_='star-rating')['class'][1]
            
            # Lien vers la page détaillée
            book_url = book.h3.a['href']
            if book_url.startswith('../../../'):
                book_url = book_url.replace('../../../', 'catalogue/')
            elif not book_url.startswith('catalogue/'):
                book_url = 'catalogue/' + book_url
            
            full_url = urljoin(base_url, book_url)
            
            # Récupération des détails supplémentaires
            details = self.get_book_details(full_url)
            
            return {
                'title': title,
                'price': price_text,
                'availability': availability,
                'rating': rating,
                'url': full_url,
                **details
            }
            
        except Exception as e:
            self.logger.error(f"Error extracting book info: {e}")
            return None
    
    def get_book_details(self, book_url: str) -> Dict[str, Any]:
        """Récupère les détails depuis la page du livre"""
        try:
            response = requests.get(book_url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Description
            description_tag = soup.find('meta', attrs={'name': 'description'})
            product_description = description_tag['content'].strip() if description_tag else ""
            
            # Information produit
            product_info = {}
            table = soup.find('table', class_='table table-striped')
            if table:
                for row in table.find_all('tr'):
                    header = row.th
                    value = row.td
                    if header and value:
                        header_text = header.text.strip().lower().replace(' ', '_')
                        value_text = value.text.strip()
                        product_info[header_text] = value_text
            
            # Catégorie
            category_tag = soup.find('ul', class_='breadcrumb')
            category = "Unknown"
            if category_tag:
                category_links = category_tag.find_all('a')
                if len(category_links) >= 3:
                    category = category_links[2].text.strip()
            
            return {
                'description': product_description,
                'category': category,
                'upc': product_info.get('upc', ''),
                'product_type': product_info.get('product_type', ''),
                'price_excl_tax': product_info.get('price_(excl_tax)', ''),
                'price_incl_tax': product_info.get('price_(incl_tax)', ''),
                'tax': product_info.get('tax', ''),
                'availability_stock': product_info.get('availability', ''),
                'number_of_reviews': product_info.get('number_of_reviews', '')
            }
            
        except Exception as e:
            self.logger.error(f"Error getting book details from {book_url}: {e}")
            return {
                'description': '',
                'category': 'Unknown',
                'upc': '',
                'product_type': '',
                'price_excl_tax': '',
                'price_incl_tax': '',
                'tax': '',
                'availability_stock': '',
                'number_of_reviews': ''
            }
    
    def clean_text_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Nettoie et standardise les champs texte"""
        self.logger.info("Cleaning text data")
        df_clean = df.copy()
        
        # Nettoyage des titres
        df_clean['title_clean'] = df_clean['title'].apply(self.clean_title)
        
        # Nettoyage des descriptions
        df_clean['description_clean'] = df_clean['description'].apply(self.clean_description)
        
        # Standardisation de la disponibilité
        df_clean['availability_clean'] = df_clean['availability_stock'].apply(
            self.standardize_availability
        )
        
        # Nettoyage du type de produit
        df_clean['product_type_clean'] = df_clean['product_type'].apply(
            self.standardize_product_type
        )
        
        # Nettoyage de la catégorie
        df_clean['category_clean'] = df_clean['category'].apply(self.clean_category)
        
        return df_clean
    
    def clean_title(self, title: str) -> str:
        """Nettoie et normalise les titres"""
        if pd.isna(title) or title == '':
            return "Unknown Title"
        
        try:
            # Normalisation Unicode
            title = unicodedata.normalize('NFKC', str(title))
            
            # Suppression des caractères spéciaux problématiques
            title = re.sub(r'[^\w\s\-\.\',!?&]', '', title)
            
            # Standardisation de la casse
            title = title.strip().title()
            
            # Correction des espaces multiples
            title = re.sub(r'\s+', ' ', title)
            
            return title
        except Exception as e:
            self.logger.warning(f"Error cleaning title '{title}': {e}")
            return "Unknown Title"
    
    def clean_description(self, description: str) -> str:
        """Nettoie les descriptions"""
        if pd.isna(description) or description == '':
            return "No description available"
        
        try:
            # Normalisation Unicode
            description = unicodedata.normalize('NFKC', str(description))
            
            # Suppression des caractères de contrôle
            description = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', description)
            
            # Nettoyage des espaces
            description = re.sub(r'\s+', ' ', description).strip()
            
            # Limite la longueur
            if len(description) > 1000:
                description = description[:997] + "..."
            
            return description
        except Exception as e:
            self.logger.warning(f"Error cleaning description: {e}")
            return "No description available"
    
    def clean_category(self, category: str) -> str:
        """Nettoie et standardise les catégories"""
        if pd.isna(category) or category == '':
            return "Unknown"
        
        try:
            category = str(category).strip().title()
            # Suppression des numéros dans les catégories
            category = re.sub(r'\d+', '', category).strip()
            return category if category else "Unknown"
        except:
            return "Unknown"
    
    def standardize_availability(self, availability: str) -> str:
        """Standardise le format de disponibilité"""
        if pd.isna(availability):
            return "Unknown"
        
        availability = str(availability).lower()
        
        if 'in stock' in availability:
            stock_match = re.search(r'\((\d+) available\)', availability)
            if stock_match:
                return f"In Stock ({stock_match.group(1)})"
            return "In Stock"
        elif 'out of stock' in availability:
            return "Out of Stock"
        else:
            return "Unknown"
    
    def standardize_product_type(self, product_type: str) -> str:
        """Standardise le type de produit"""
        if pd.isna(product_type) or product_type == '':
            return "Unknown"
        
        product_type = str(product_type).strip().title()
        
        # Mapping des types standardisés
        type_mapping = {
            'Books': 'Book',
            'Book': 'Book',
            'Ebook': 'E-Book',
            'E-Book': 'E-Book',
            'Digital': 'E-Book',
            'Paper': 'Paperback',
            'Paperback': 'Paperback',
            'Hardcover': 'Hardcover'
        }
        
        return type_mapping.get(product_type, product_type)
    
    def clean_numeric_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Nettoie et convertit les données numériques"""
        self.logger.info("Cleaning numeric data")
        df_clean = df.copy()
        
        # Conversion des prix
        price_columns = ['price', 'price_excl_tax', 'price_incl_tax', 'tax']
        for col in price_columns:
            if col in df_clean.columns:
                df_clean[f'{col}_numeric'] = df_clean[col].apply(self.extract_price)
        
        # Conversion du nombre de reviews
        if 'number_of_reviews' in df_clean.columns:
            df_clean['number_of_reviews_numeric'] = pd.to_numeric(
                df_clean['number_of_reviews'], errors='coerce'
            ).fillna(0).astype(int)
        
        # Conversion du rating
        if 'rating' in df_clean.columns:
            rating_mapping = {
                'One': 1, 'Two': 2, 'Three': 3, 
                'Four': 4, 'Five': 5, 'Zero': 0
            }
            df_clean['rating_numeric'] = df_clean['rating'].map(rating_mapping).fillna(0)
        
        return df_clean
    
    def extract_price(self, price_text: str) -> float:
        """Extrait la valeur numérique d'un prix"""
        if pd.isna(price_text) or price_text == '':
            return np.nan
        
        try:
            # Extraction du nombre (supprime £, €, $, etc.)
            match = re.search(r'[\d\.]+', str(price_text))
            if match:
                return float(match.group())
            return np.nan
        except:
            return np.nan
    
    def detect_anomalies(self, df: pd.DataFrame) -> Dict[str, List[int]]:
        """Détecte automatiquement les anomalies dans les données"""
        self.logger.info("Detecting anomalies")
        anomalies = {}
        
        # Anomalies de prix
        price_cols = [col for col in df.columns if 'price' in col and 'numeric' in col]
        for col in price_cols:
            if col in df.columns:
                anomalies[f'{col}_outliers'] = self.detect_price_anomalies(df[col])
        
        # Anomalies de stock
        anomalies['stock_anomalies'] = self.detect_stock_anomalies(df)
        
        # Anomalies textuelles
        anomalies['text_anomalies'] = self.detect_text_anomalies(df)
        
        # Incohérences de données
        anomalies['data_inconsistencies'] = self.detect_data_inconsistencies(df)
        
        # Anomalies de rating
        anomalies['rating_anomalies'] = self.detect_rating_anomalies(df)
        
        return anomalies
    
    def detect_price_anomalies(self, price_series: pd.Series) -> List[int]:
        """Détecte les anomalies de prix avec IQR"""
        if price_series.empty or price_series.isna().all():
            return []
        
        try:
            Q1 = price_series.quantile(0.25)
            Q3 = price_series.quantile(0.75)
            IQR = Q3 - Q1
            
            if IQR == 0:  # Toutes les valeurs sont identiques
                return []
            
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            outliers = price_series[
                (price_series < lower_bound) | (price_series > upper_bound)
            ]
            
            return outliers.index.tolist()
        except:
            return []
    
    def detect_stock_anomalies(self, df: pd.DataFrame) -> List[int]:
        """Détecte les anomalies de stock"""
        anomalies = []
        
        try:
            # Livres avec prix mais sans stock
            price_cols = [col for col in df.columns if 'price' in col and 'numeric' in col]
            for price_col in price_cols:
                if price_col in df.columns:
                    mask = (df[price_col] > 0) & (df['availability_clean'] == 'Out of Stock')
                    anomalies.extend(df[mask].index.tolist())
        except:
            pass
        
        return list(set(anomalies))
    
    def detect_text_anomalies(self, df: pd.DataFrame) -> List[int]:
        """Détecte les anomalies textuelles"""
        anomalies = []
        
        try:
            # Titres trop courts ou trop longs
            if 'title_clean' in df.columns:
                title_lengths = df['title_clean'].str.len()
                short_titles = df[title_lengths < 2].index.tolist()
                long_titles = df[title_lengths > 200].index.tolist()
                
                anomalies.extend(short_titles)
                anomalies.extend(long_titles)
            
            # Descriptions vides ou trop courtes
            if 'description_clean' in df.columns:
                desc_mask = df['description_clean'].str.len() < 5
                empty_descs = df[desc_mask].index.tolist()
                anomalies.extend(empty_descs)
        except:
            pass
        
        return list(set(anomalies))
    
    def detect_rating_anomalies(self, df: pd.DataFrame) -> List[int]:
        """Détecte les anomalies de rating"""
        anomalies = []
        
        try:
            if 'rating_numeric' in df.columns:
                # Ratings hors de l'échelle 1-5
                invalid_ratings = df[
                    (df['rating_numeric'] < 0) | (df['rating_numeric'] > 5)
                ].index.tolist()
                anomalies.extend(invalid_ratings)
        except:
            pass
        
        return list(set(anomalies))
    
    def detect_data_inconsistencies(self, df: pd.DataFrame) -> List[int]:
        """Détecte les incohérences entre les données"""
        inconsistencies = []
        
        try:
            # Prix incohérents (taxe > prix)
            if all(col in df.columns for col in ['tax_numeric', 'price_incl_tax_numeric']):
                mask = df['tax_numeric'] > df['price_incl_tax_numeric']
                tax_inconsistencies = df[mask].index.tolist()
                inconsistencies.extend(tax_inconsistencies)
            
            # Prix excl tax > prix incl tax
            if all(col in df.columns for col in ['price_excl_tax_numeric', 'price_incl_tax_numeric']):
                mask = df['price_excl_tax_numeric'] > df['price_incl_tax_numeric']
                price_inconsistencies = df[mask].index.tolist()
                inconsistencies.extend(price_inconsistencies)
        except:
            pass
        
        return list(set(inconsistencies))
    
    def impute_missing_values(self, df: pd.DataFrame) -> pd.DataFrame:
        """Impute les valeurs manquantes de manière intelligente"""
        self.logger.info("Imputing missing values")
        df_imputed = df.copy()
        
        # Imputation des prix manquants
        price_cols = [col for col in df.columns if 'price' in col and 'numeric' in col]
        for col in price_cols:
            if col in df_imputed.columns:
                df_imputed[col] = self.impute_prices(df_imputed, col)
        
        # Imputation du rating
        if 'rating_numeric' in df_imputed.columns:
            df_imputed['rating_numeric'] = df_imputed['rating_numeric'].fillna(
                df_imputed['rating_numeric'].median()
            )
        
        # Imputation des reviews
        if 'number_of_reviews_numeric' in df_imputed.columns:
            df_imputed['number_of_reviews_numeric'] = df_imputed[
                'number_of_reviews_numeric'
            ].fillna(0)
        
        # Imputation du type de produit
        if 'product_type_clean' in df_imputed.columns:
            df_imputed['product_type_clean'] = df_imputed['product_type_clean'].fillna('Book')
        
        return df_imputed
    
    def impute_prices(self, df: pd.DataFrame, price_col: str) -> pd.Series:
        """Impute les prix manquants basé sur des similarités"""
        series = df[price_col].copy()
        
        if series.isna().sum() > 0:
            # Utilise la médiane par type de produit
            if 'product_type_clean' in df.columns:
                median_by_type = df.groupby('product_type_clean')[price_col].transform('median')
                series = series.fillna(median_by_type)
            
            # Si toujours des NaN, utilise la médiane globale
            series = series.fillna(series.median())
        
        return series
    
    def cross_validate_data(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Effectue une validation croisée des données"""
        self.logger.info("Cross-validating data")
        validations = {}
        
        # Validation prix taxe inclus/excluse
        validations['tax_validation'] = self.validate_tax_consistency(df)
        
        # Validation cohérence stock/prix
        validations['stock_price_validation'] = self.validate_stock_price_consistency(df)
        
        # Validation intégrité URLs
        validations['url_validation'] = self.validate_urls(df)
        
        # Validation cohérence rating/reviews
        validations['rating_validation'] = self.validate_rating_consistency(df)
        
        # Validation données de base
        validations['basic_validation'] = self.validate_basic_data(df)
        
        return validations
    
    def validate_tax_consistency(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Valide la cohérence entre prix avec et sans taxes"""
        inconsistencies = []
        
        try:
            if all(col in df.columns for col in ['price_incl_tax_numeric', 'price_excl_tax_numeric', 'tax_numeric']):
                mask = abs(
                    df['price_incl_tax_numeric'] - df['price_excl_tax_numeric'] - df['tax_numeric']
                ) > 0.01
                inconsistencies = df[mask].index.tolist()
        except:
            pass
        
        return {
            'inconsistent_records': inconsistencies,
            'message': f"{len(inconsistencies)} incohérences taxes détectées",
            'status': 'WARNING' if inconsistencies else 'OK'
        }
    
    def validate_stock_price_consistency(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Valide la cohérence stock/prix"""
        inconsistencies = []
        
        try:
            if all(col in df.columns for col in ['availability_clean', 'price_numeric']):
                mask = (df['availability_clean'] == 'Out of Stock') & (df['price_numeric'] > 0)
                inconsistencies = df[mask].index.tolist()
        except:
            pass
        
        return {
            'inconsistent_records': inconsistencies,
            'message': f"{len(inconsistencies)} livres avec stock épuisé mais prix positif",
            'status': 'WARNING' if inconsistencies else 'OK'
        }
    
    def validate_urls(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Valide l'intégrité des URLs"""
        invalid_urls = []
        
        try:
            if 'url' in df.columns:
                for idx, url in df['url'].items():
                    if not isinstance(url, str) or not url.startswith('http'):
                        invalid_urls.append(idx)
                    elif len(url) < 10:  # URL trop courte
                        invalid_urls.append(idx)
        except:
            pass
        
        return {
            'inconsistent_records': invalid_urls,
            'message': f"{len(invalid_urls)} URLs invalides détectées",
            'status': 'ERROR' if invalid_urls else 'OK'
        }
    
    def validate_rating_consistency(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Valide la cohérence entre rating et nombre de reviews"""
        inconsistencies = []
        
        try:
            if all(col in df.columns for col in ['rating_numeric', 'number_of_reviews_numeric']):
                # Livres avec rating mais sans reviews
                mask = (df['rating_numeric'] > 0) & (df['number_of_reviews_numeric'] == 0)
                inconsistencies = df[mask].index.tolist()
        except:
            pass
        
        return {
            'inconsistent_records': inconsistencies,
            'message': f"{len(inconsistencies)} livres avec rating mais sans reviews",
            'status': 'WARNING' if inconsistencies else 'OK'
        }
    
    def validate_basic_data(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Validation des données de base"""
        issues = []
        
        try:
            # Titres manquants
            if 'title_clean' in df.columns:
                missing_titles = df[df['title_clean'] == 'Unknown Title'].index.tolist()
                issues.extend(missing_titles)
            
            # Prix négatifs ou nuls
            price_cols = [col for col in df.columns if 'price' in col and 'numeric' in col]
            for col in price_cols:
                if col in df.columns:
                    negative_prices = df[df[col] <= 0].index.tolist()
                    issues.extend(negative_prices)
        except:
            pass
        
        return {
            'inconsistent_records': list(set(issues)),
            'message': f"{len(set(issues)) problèmes de données de base détectés",
            'status': 'WARNING' if issues else 'OK'
        }
    
    def calculate_quality_metrics(self, df_original: pd.DataFrame, df_cleaned: pd.DataFrame, 
                                anomalies: Dict[str, List[int]], validations: Dict[str, Any]) -> Dict[str, float]:
        """Calcule les métriques de qualité des données"""
        self.logger.info("Calculating quality metrics")
        metrics = {}
        
        # Complétude
        metrics['completeness'] = self.calculate_completeness(df_cleaned)
        
        # Exactitude
        metrics['accuracy'] = self.calculate_accuracy(df_cleaned, validations)
        
        # Cohérence
        metrics['consistency'] = self.calculate_consistency(validations)
        
        # Uniformité
        metrics['uniformity'] = self.calculate_uniformity(df_cleaned)
        
        # Taux d'anomalies
        metrics['anomaly_rate'] = self.calculate_anomaly_rate(df_cleaned, anomalies)
        
        # Validité
        metrics['validity'] = self.calculate_validity(df_cleaned)
        
        # Score de qualité global
        metrics['overall_quality_score'] = self.calculate_overall_quality_score(metrics)
        
        self.quality_metrics = metrics
        return metrics
    
    def calculate_completeness(self, df: pd.DataFrame) -> float:
        """Calcule le taux de complétude"""
        if df.empty:
            return 0.0
        
        total_cells = df.size
        missing_cells = df.isna().sum().sum()
        
        if total_cells == 0:
            return 0.0
        
        return 1 - (missing_cells / total_cells)
    
    def calculate_accuracy(self, df: pd.DataFrame, validations: Dict[str, Any]) -> float:
        """Calcule le taux d'exactitude"""
        if df.empty:
            return 0.0
        
        total_validations = sum(len(v['inconsistent_records']) for v in validations.values())
        total_records = len(df)
        
        if total_records == 0:
            return 0.0
        
        accuracy_issues = total_validations / total_records
        return 1 - min(accuracy_issues, 1.0)
    
    def calculate_consistency(self, validations: Dict[str, Any]) -> float:
        """Calcule le taux de cohérence"""
        total_inconsistencies = sum(len(v['inconsistent_records']) for v in validations.values())
        total_checks = len(validations) * 100  # Normalisation
        
        if total_checks == 0:
            return 1.0
        
        consistency_issues = total_inconsistencies / total_checks
        return 1 - min(consistency_issues, 1.0)
    
    def calculate_uniformity(self, df: pd.DataFrame) -> float:
        """Calcule le taux d'uniformité"""
        if df.empty:
            return 0.0
        
        text_columns = ['title_clean', 'description_clean', 'product_type_clean', 'category_clean']
        uniformity_scores = []
        
        for col in text_columns:
            if col in df.columns:
                # Mesure la standardisation des formats
                unique_ratio = df[col].nunique() / len(df)
                uniformity_scores.append(1 - unique_ratio)
        
        return np.mean(uniformity_scores) if uniformity_scores else 1.0
    
    def calculate_validity(self, df: pd.DataFrame) -> float:
        """Calcule le taux de validité"""
        if df.empty:
            return 0.0
        
        valid_records = len(df)
        total_records = len(df)
        
        # Vérification des prix valides
        price_cols = [col for col in df.columns if 'price' in col and 'numeric' in col]
        for col in price_cols:
            if col in df.columns:
                invalid_prices = df[df[col] <= 0].index.tolist()
                valid_records -= len(invalid_prices) / len(price_cols)
        
        # Vérification des ratings valides
        if 'rating_numeric' in df.columns:
            invalid_ratings = df[
                (df['rating_numeric'] < 0) | (df['rating_numeric'] > 5)
            ].index.tolist()
            valid_records -= len(invalid_ratings)
        
        if total_records == 0:
            return 0.0
        
        return max(valid_records / total_records, 0.0)
    
    def calculate_anomaly_rate(self, df: pd.DataFrame, anomalies: Dict[str, List[int]]) -> float:
        """Calcule le taux d'anomalies"""
        if df.empty:
            return 0.0
        
        total_anomalies = sum(len(anomaly_list) for anomaly_list in anomalies.values())
        unique_anomalies = len(set(
            idx for anomaly_list in anomalies.values() for idx in anomaly_list
        ))
        
        return unique_anomalies / len(df) if len(df) > 0 else 0.0
    
    def calculate_overall_quality_score(self, metrics: Dict[str, float]) -> float:
        """Calcule un score de qualité global"""
        weights = {
            'completeness': 0.20,
            'accuracy': 0.25,
            'consistency': 0.20,
            'uniformity': 0.10,
            'validity': 0.15,
            'anomaly_rate': 0.10  # Inversé car c'est un taux d'erreur
        }
        
        score = 0
        for metric, weight in weights.items():
            if metric == 'anomaly_rate':
                score += (1 - metrics[metric]) * weight
            else:
                score += metrics[metric] * weight
        
        return min(max(score, 0.0), 1.0)
    
    def generate_quality_report(self, df_original: pd.DataFrame, df_cleaned: pd.DataFrame, 
                              anomalies: Dict[str, List[int]], validations: Dict[str, Any], 
                              metrics: Dict[str, float]) -> Dict[str, Any]:
        """Génère un rapport complet de qualité"""
        self.logger.info("Generating quality report")
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'dataset_info': {
                'original_records': len(df_original),
                'cleaned_records': len(df_cleaned),
                'original_columns': len(df_original.columns),
                'cleaned_columns': len(df_cleaned.columns),
                'data_cleaning_time': 'N/A'
            },
            'quality_metrics': metrics,
            'anomalies_detected': {
                anomaly_type: {
                    'count': len(anomaly_list),
                    'records': anomaly_list[:10]  # Premier 10 seulement pour le rapport
                }
                for anomaly_type, anomaly_list in anomalies.items()
            },
            'validation_results': {
                validation_type: {
                    'message': result['message'],
                    'status': result['status'],
                    'count': len(result['inconsistent_records'])
                }
                for validation_type, result in validations.items()
            },
            'data_cleaning_summary': self.get_cleaning_summary(df_original, df_cleaned),
            'recommendations': self.generate_recommendations(metrics, anomalies, validations),
            'success_rate': self.calculate_success_rate(metrics)
        }
        
        return report
    
    def get_cleaning_summary(self, df_original: pd.DataFrame, df_cleaned: pd.DataFrame) -> Dict[str, Any]:
        """Résumé des opérations de nettoyage"""
        summary = {}
        
        try:
            # Comparaison des valeurs manquantes
            original_missing = df_original.isna().sum().sum()
            cleaned_missing = df_cleaned.isna().sum().sum()
            summary['missing_values_reduction'] = original_missing - cleaned_missing
            summary['missing_values_reduction_percent'] = (
                (original_missing - cleaned_missing) / original_missing * 100 
                if original_missing > 0 else 0
            )
            
            # Nouvelles colonnes créées
            new_columns = set(df_cleaned.columns) - set(df_original.columns)
            summary['new_columns_created'] = list(new_columns)
            
            # Statistiques de base
            summary['total_operations'] = len(new_columns) + 5  # Estimation
            
        except Exception as e:
            self.logger.error(f"Error generating cleaning summary: {e}")
            summary['error'] = str(e)
        
        return summary
    
    def calculate_success_rate(self, metrics: Dict[str, float]) -> float:
        """Calcule le taux de succès global"""
        key_metrics = ['completeness', 'accuracy', 'consistency', 'validity']
        if all(metric in metrics for metric in key_metrics):
            return np.mean([metrics[metric] for metric in key_metrics])
        return metrics.get('overall_quality_score', 0.0)
    
    def generate_recommendations(self, metrics: Dict[str, float], anomalies: Dict[str, List[int]], 
                               validations: Dict[str, Any]) -> List[str]:
        """Génère des recommandations d'amélioration"""
        recommendations = []
        
        # Recommandations basées sur les métriques
        if metrics.get('completeness', 0) < 0.95:
            recommendations.append(
                "🔸 Améliorer la collecte des données pour réduire les valeurs manquantes"
            )
        
        if metrics.get('accuracy', 0) < 0.90:
            recommendations.append(
                "🔸 Implémenter des validations supplémentaires pour améliorer l'exactitude"
            )
        
        if metrics.get('consistency', 0) < 0.85:
            recommendations.append(
                "🔸 Revérifier les règles métier pour assurer la cohérence des données"
            )
        
        if metrics.get('validity', 0) < 0.90:
            recommendations.append(
                "🔸 Renforcer les contrôles de validation des données à la source"
            )
        
        # Recommandations spécifiques basées sur les anomalies
        total_anomalies = sum(len(anomaly_list) for anomaly_list in anomalies.values())
        if total_anomalies > 0:
            recommendations.append(
                f"🔸 Investiguer et corriger manuellement {total_anomalies} anomalies détectées"
            )
        
        # Recommandations basées sur les validations
        critical_issues = sum(
            1 for v in validations.values() 
            if v.get('status') == 'ERROR' and len(v.get('inconsistent_records', [])) > 0
        )
        if critical_issues > 0:
            recommendations.append(
                f"🔸 Corriger en priorité {critical_issues} problèmes critiques détectés"
            )
        
        if not recommendations:
            recommendations.append("✅ Aucune action corrective majeure nécessaire")
        
        return recommendations
    
    def visualize_quality_report(self, metrics: Dict[str, float], report: Dict[str, Any]):
        """Crée des visualisations pour le rapport de qualité"""
        try:
            fig, axes = plt.subplots(2, 2, figsize=(15, 12))
            fig.suptitle('Rapport de Qualité des Données - Books to Scrape', fontsize=16, fontweight='bold')
            
            # Métriques de qualité
            quality_data = {k: v for k, v in metrics.items() if k != 'overall_quality_score'}
            colors = plt.cm.Set3(np.linspace(0, 1, len(quality_data)))
            bars = axes[0, 0].bar(quality_data.keys(), quality_data.values(), color=colors)
            axes[0, 0].set_title('Métriques de Qualité des Données', fontweight='bold')
            axes[0, 0].tick_params(axis='x', rotation=45)
            axes[0, 0].set_ylim(0, 1)
            
            # Ajouter les valeurs sur les barres
            for bar, value in zip(bars, quality_data.values()):
                axes[0, 0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                               f'{value:.1%}', ha='center', va='bottom')
            
            # Score global
            overall_score = metrics.get('overall_quality_score', 0)
            colors_pie = ['#2ecc71', '#e74c3c'] if overall_score >= 0.8 else ['#e74c3c', '#2ecc71']
            axes[0, 1].pie([overall_score, 1 - overall_score], 
                          labels=['Qualité', 'À améliorer'], 
                          colors=colors_pie, 
                          autopct='%1.1f%%',
                          startangle=90)
            axes[0, 1].set_title(f'Score de Qualité Global: {overall_score:.2%}', fontweight='bold')
            
            # Anomalies par type
            anomalies_data = report['anomalies_detected']
            if anomalies_data:
                anomaly_types = list(anomalies_data.keys())
                anomaly_counts = [data['count'] for data in anomalies_data.values()]
                
                colors_anomalies = plt.cm.Reds(np.linspace(0.4, 0.8, len(anomaly_types)))
                bars_anomalies = axes[1, 0].bar(anomaly_types, anomaly_counts, color=colors_anomalies)
                axes[1, 0].set_title('Anomalies Détectées par Type', fontweight='bold')
                axes[1, 0].tick_params(axis='x', rotation=45)
                
                # Ajouter les counts sur les barres
                for bar, count in zip(bars_anomalies, anomaly_counts):
                    axes[1, 0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                                   f'{count}', ha='center', va='bottom')
            
            # Statut des validations
            validation_data = report['validation_results']
            if validation_data:
                validation_types = list(validation_data.keys())
                validation_status = [1 if data['status'] == 'OK' else 0 for data in validation_data.values()]
                validation_colors = ['#2ecc71' if status == 1 else '#e74c3c' for status in validation_status]
                
                bars_validation = axes[1, 1].bar(validation_types, validation_status, color=validation_colors)
                axes[1, 1].set_title('Statut des Validations', fontweight='bold')
                axes[1, 1].tick_params(axis='x', rotation=45)
                axes[1, 1].set_ylim(0, 1)
                axes[1, 1].set_yticks([0, 1])
                axes[1, 1].set_yticklabels(['Échec', 'Succès'])
            
            plt.tight_layout()
            plt.savefig('quality_report.png', dpi=300, bbox_inches='tight')
            plt.show()
            
        except Exception as e:
            self.logger.error(f"Error creating visualizations: {e}")
    
    def save_cleaned_data(self, df: pd.DataFrame, filename: str = "cleaned_books_data.csv"):
        """Sauvegarde les données nettoyées"""
        try:
            df.to_csv(filename, index=False, encoding='utf-8')
            self.logger.info(f"Données nettoyées sauvegardées dans {filename}")
        except Exception as e:
            self.logger.error(f"Error saving cleaned data: {e}")
    
    def run_complete_pipeline(self, max_pages: int = 2) -> Dict[str, Any]:
        """Exécute le pipeline complet de data cleaning"""
        start_time = time.time()
        self.logger.info("🚀 Début du pipeline de data cleaning")
        
        try:
            # Étape 1: Collecte des données
            self.logger.info("📥 Étape 1: Collecte des données")
            df_raw = self.scrape_books_data(max_pages=max_pages)
            
            if df_raw.empty:
                self.logger.error("❌ Aucune donnée collectée")
                return None
            
            # Étape 2: Nettoyage initial
            self.logger.info("🧹 Étape 2: Nettoyage et standardisation")
            df_cleaned = self.clean_text_data(df_raw)
            df_cleaned = self.clean_numeric_data(df_cleaned)
            
            # Étape 3: Détection d'anomalies
            self.logger.info("🔍 Étape 3: Détection d'anomalies")
            anomalies = self.detect_anomalies(df_cleaned)
            
            # Étape 4: Imputation
            self.logger.info("🔄 Étape 4: Imputation des valeurs manquantes")
            df_imputed = self.impute_missing_values(df_cleaned)
            
            # Étape 5: Validation croisée
            self.logger.info("✅ Étape 5: Validation croisée")
            validations = self.cross_validate_data(df_imputed)
            
            # Étape 6: Métriques de qualité
            self.logger.info("📊 Étape 6: Calcul des métriques de qualité")
            metrics = self.calculate_quality_metrics(df_raw, df_imputed, anomalies, validations)
            
            # Étape 7: Rapport final
            self.logger.info("📋 Étape 7: Génération du rapport")
            report = self.generate_quality_report(df_raw, df_imputed, anomalies, validations, metrics)
            
            # Mise à jour du temps d'exécution
            report['dataset_info']['data_cleaning_time'] = f"{time.time() - start_time:.2f} seconds"
            
            # Étape 8: Visualisation
            self.logger.info("📈 Étape 8: Création des visualisations")
            self.visualize_quality_report(metrics, report)
            
            # Étape 9: Sauvegarde
            self.logger.info("💾 Étape 9: Sauvegarde des données")
            self.save_cleaned_data(df_imputed)
            
            self.logger.info("✅ Pipeline terminé avec succès")
            
            return {
                'raw_data': df_raw,
                'cleaned_data': df_imputed,
                'anomalies': anomalies,
                'validations': validations,
                'metrics': metrics,
                'report': report
            }
            
        except Exception as e:
            self.logger.error(f"❌ Erreur lors de l'exécution du pipeline: {e}")
            return None

def print_detailed_report(results: Dict[str, Any]):
    """Affiche un rapport détaillé"""
    if not results:
        print("❌ Aucun résultat à afficher")
        return
    
    report = results['report']
    metrics = results['metrics']
    
    print("\n" + "="*70)
    print("📊 RAPPORT FINAL DE DATA CLEANING - BOOKS TO SCRAPE")
    print("="*70)
    
    print(f"\n📋 INFORMATIONS GÉNÉRALES:")
    print(f"   • Timestamp: {report['timestamp']}")
    print(f"   • Temps de traitement: {report['dataset_info']['data_cleaning_time']}")
    print(f"   • Enregistrements initiaux: {report['dataset_info']['original_records']}")
    print(f"   • Enregistrements nettoyés: {report['dataset_info']['cleaned_records']}")
    print(f"   • Colonnes créées: {len(report['dataset_info']['new_columns_created'])}")
    
    print(f"\n🎯 MÉTRIQUES DE QUALITÉ:")
    for metric, value in metrics.items():
        emoji = "✅" if value >= 0.8 else "⚠️" if value >= 0.6 else "❌"
        print(f"   {emoji} {metric.replace('_', ' ').title():<25} {value:.2%}")
    
    print(f"\n🚨 ANOMALIES DÉTECTÉES:")
    total_anomalies = 0
    for anomaly_type, data in report['anomalies_detected'].items():
        count = data['count']
        total_anomalies += count
        emoji = "🔴" if count > 5 else "🟡" if count > 0 else "🟢"
        print(f"   {emoji} {anomaly_type:<30} {count:>3} anomalies")
    
    print(f"\n✅ RÉSULTATS DES VALIDATIONS:")
    for validation_type, data in report['validation_results'].items():
        status_emoji = "✅" if data['status'] == 'OK' else "⚠️" if data['status'] == 'WARNING' else "❌"
        print(f"   {status_emoji} {validation_type:<25} {data['message']}")
    
    print(f"\n💡 RECOMMANDATIONS:")
    for i, recommendation in enumerate(report['recommendations'], 1):
        print(f"   {i}. {recommendation}")
    
    print(f"\n🎉 SCORE FINAL: {metrics['overall_quality_score']:.2%}")
    print("="*70)

# Utilisation du pipeline
if __name__ == "__main__":
    print("🚀 Initialisation du pipeline de data cleaning...")
    
    # Création et exécution du cleaner
    cleaner = BookDataCleaner()
    results = cleaner.run_complete_pipeline(max_pages=2)
    
    # Affichage du rapport
    if results:
        print_detailed_report(results)
        
        # Sauvegarde du rapport détaillé
        import json
        with open('detailed_quality_report.json', 'w', encoding='utf-8') as f:
            json.dump(results['report'], f, indent=2, ensure_ascii=False)
        
        print(f"\n💾 Fichiers générés:")
        print("   • cleaned_books_data.csv - Données nettoyées")
        print("   • quality_report.png - Visualisations du rapport")
        print("   • detailed_quality_report.json - Rapport détaillé")
        print("   • data_cleaning.log - Logs d'exécution")
    else:
        print("❌ Le pipeline a échoué. Vérifiez les logs pour plus de détails.")