import requests
from bs4 import BeautifulSoup
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.backends.backend_pdf import PdfPages
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import re
import time
from scipy import stats
import warnings
warnings.filterwarnings('ignore')

class BooksToScrapeAnalyzer:
    def __init__(self, base_url="https://books.toscrape.com/"):
        self.base_url = base_url
        self.books_data = []
        
    def scrape_all_books(self):
        """Scrape tous les livres de toutes les catégories"""
        print("Début du scraping...")
        
        # Récupérer toutes les catégories
        categories = self.get_categories()
        
        for category_name, category_url in categories.items():
            print(f"Scraping de la catégorie: {category_name}")
            self.scrape_category(category_name, category_url)
            time.sleep(0.5)  # Respect du serveur
            
        print(f"Scraping terminé! {len(self.books_data)} livres récupérés.")
            
    def get_categories(self):
        """Récupère toutes les catégories disponibles"""
        try:
            response = requests.get(self.base_url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            categories = {}
            sidebar = soup.find('div', class_='side_categories')
            if sidebar:
                category_links = sidebar.find_all('a')
                for link in category_links[1:]:  # Skip "Books"
                    category_name = link.text.strip()
                    category_url = self.base_url + link['href']
                    categories[category_name] = category_url
                    
            return categories
        except Exception as e:
            print(f"Erreur lors de la récupération des catégories: {e}")
            return {}
    
    def scrape_category(self, category_name, category_url):
        """Scrape tous les livres d'une catégorie"""
        page_url = category_url
        
        while page_url:
            try:
                response = requests.get(page_url)
                soup = BeautifulSoup(response.content, 'html.parser')
                
                books = soup.find_all('article', class_='product_pod')
                
                for book in books:
                    book_data = self.extract_book_data(book, category_name)
                    if book_data:
                        self.books_data.append(book_data)
                
                # Vérifier s'il y a une page suivante
                next_button = soup.find('li', class_='next')
                if next_button:
                    next_link = next_button.find('a')['href']
                    # Gérer les URLs relatives
                    if 'catalogue' in next_link:
                        page_url = self.base_url + next_link
                    else:
                        current_dir = '/'.join(page_url.split('/')[:-1]) + '/'
                        page_url = current_dir + next_link
                else:
                    page_url = None
                    
                time.sleep(0.3)
            except Exception as e:
                print(f"Erreur lors du scraping de {page_url}: {e}")
                break
                
    def extract_book_data(self, book, category_name):
        """Extrait les données d'un livre individuel"""
        try:
            # Titre
            title = book.h3.a['title']
            
            # Prix
            price_text = book.find('p', class_='price_color').text
            price = float(re.sub(r'[^\d.]', '', price_text))
            
            # Disponibilité
            availability_elem = book.find('p', class_='instock availability')
            availability = availability_elem.text.strip() if availability_elem else "Unknown"
            in_stock = "In stock" in availability
            
            # Rating
            rating_elem = book.find('p', class_='star-rating')
            rating_class = rating_elem['class'][1] if rating_elem else 'Zero'
            rating_map = {'One': 1, 'Two': 2, 'Three': 3, 'Four': 4, 'Five': 5, 'Zero': 0}
            rating = rating_map.get(rating_class, 0)
            
            # Lien pour plus de détails
            book_link = book.h3.a['href']
            if 'catalogue' in book_link:
                full_book_url = self.base_url + book_link
            else:
                full_book_url = self.base_url + 'catalogue/' + book_link
            
            return {
                'title': title,
                'price': price,
                'rating': rating,
                'category': category_name,
                'in_stock': in_stock,
                'availability': availability,
                'url': full_book_url
            }
            
        except Exception as e:
            print(f"Erreur lors de l'extraction: {e}")
            return None
    
    def create_dataframe(self):
        """Crée un DataFrame pandas avec les données scrapées"""
        self.df = pd.DataFrame(self.books_data)
        return self.df

class BooksAnalysis:
    def __init__(self, df):
        self.df = df
        self.setup_plot_style()
    
    def setup_plot_style(self):
        """Configure le style des graphiques"""
        plt.style.use('seaborn-v0_8')
        sns.set_palette("husl")
    
    def calculate_price_stats_by_rating_category(self):
        """Calcule le prix moyen par note et par catégorie"""
        # Prix moyen par note
        avg_price_by_rating = self.df.groupby('rating')['price'].agg(['mean', 'median', 'std']).round(2)
        
        # Prix moyen par catégorie
        avg_price_by_category = self.df.groupby('category')['price'].agg(['mean', 'median', 'std']).round(2)
        
        # Prix moyen par note et catégorie
        avg_price_rating_category = self.df.groupby(['rating', 'category'])['price'].mean().unstack().round(2)
        
        return {
            'by_rating': avg_price_by_rating,
            'by_category': avg_price_by_category,
            'by_rating_category': avg_price_rating_category
        }
    
    def identify_price_trends(self):
        """Identifie les tendances de prix"""
        trends = {}
        
        # Prix moyen global
        trends['global_avg_price'] = self.df['price'].mean()
        
        # Top 5 catégories les plus chères
        trends['expensive_categories'] = self.df.groupby('category')['price'].mean().nlargest(5)
        
        # Top 5 catégories les moins chères
        trends['cheap_categories'] = self.df.groupby('category')['price'].mean().nsmallest(5)
        
        # Distribution des prix
        trends['price_distribution'] = self.df['price'].describe()
        
        return trends
    
    def detect_out_of_stock_books(self):
        """Détecte les livres en rupture de stock"""
        out_of_stock = self.df[~self.df['in_stock']]
        
        stats = {
            'total_out_of_stock': len(out_of_stock),
            'percentage_out_of_stock': (len(out_of_stock) / len(self.df)) * 100,
            'out_of_stock_by_category': out_of_stock.groupby('category').size(),
            'out_of_stock_books': out_of_stock[['title', 'category', 'price', 'rating']]
        }
        
        return stats
    
    def analyze_rating_distribution(self):
        """Analyse la distribution des ratings"""
        rating_stats = {}
        
        # Distribution globale
        rating_stats['distribution'] = self.df['rating'].value_counts().sort_index()
        
        # Pourcentage par rating
        rating_stats['percentage'] = (self.df['rating'].value_counts(normalize=True) * 100).round(2)
        
        # Rating moyen par catégorie
        rating_stats['avg_rating_by_category'] = self.df.groupby('category')['rating'].mean().round(2)
        
        return rating_stats
    
    def calculate_correlation_price_rating(self):
        """Calcule la corrélation note/prix"""
        correlation = self.df['price'].corr(self.df['rating'])
        
        # Test de significativité
        corr_test = stats.pearsonr(self.df['price'], self.df['rating'])
        
        # Corrélation par catégorie
        corr_by_category = self.df.groupby('category').apply(
            lambda x: x['price'].corr(x['rating']) if len(x) > 1 else 0
        ).round(3)
        
        return {
            'global_correlation': correlation,
            'p_value': corr_test.pvalue,
            'correlation_by_category': corr_by_category,
            'is_significant': corr_test.pvalue < 0.05
        }

class PDFReportGenerator:
    def __init__(self, analysis, filename="rapport_analyse_livres.pdf"):
        self.analysis = analysis
        self.filename = filename
        self.df = analysis.df
        
    def generate_report(self):
        """Génère un rapport PDF complet"""
        with PdfPages(self.filename) as pdf:
            # Page 1: Résumé exécutif
            self.create_executive_summary(pdf)
            
            # Page 2: Analyse des prix
            self.create_price_analysis(pdf)
            
            # Page 3: Analyse des ratings
            self.create_rating_analysis(pdf)
            
            # Page 4: Analyse de stock
            self.create_stock_analysis(pdf)
            
            # Page 5: Corrélations
            self.create_correlation_analysis(pdf)
            
        print(f"Rapport PDF généré: {self.filename}")
    
    def create_executive_summary(self, pdf):
        """Crée la page de résumé exécutif"""
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('ANALYSE DU MARCHÉ LIVRESQUE - RÉSUMÉ EXÉCUTIF', 
                    fontsize=16, fontweight='bold')
        
        # Graphique 1: Distribution des prix
        axes[0, 0].hist(self.df['price'], bins=30, alpha=0.7, color='skyblue', edgecolor='black')
        axes[0, 0].set_title('Distribution des Prix', fontweight='bold')
        axes[0, 0].set_xlabel('Prix (£)')
        axes[0, 0].set_ylabel('Nombre de Livres')
        
        # Graphique 2: Distribution des ratings
        rating_counts = self.df['rating'].value_counts().sort_index()
        axes[0, 1].bar(rating_counts.index, rating_counts.values, color='lightcoral', alpha=0.7)
        axes[0, 1].set_title('Distribution des Notes', fontweight='bold')
        axes[0, 1].set_xlabel('Note')
        axes[0, 1].set_ylabel('Nombre de Livres')
        
        # Graphique 3: Top 10 catégories par nombre de livres
        top_categories = self.df['category'].value_counts().head(10)
        axes[1, 0].barh(range(len(top_categories)), top_categories.values)
        axes[1, 0].set_yticks(range(len(top_categories)))
        axes[1, 0].set_yticklabels(top_categories.index)
        axes[1, 0].set_title('Top 10 Catégories', fontweight='bold')
        axes[1, 0].set_xlabel('Nombre de Livres')
        
        # Graphique 4: Statut de stock
        stock_status = self.df['in_stock'].value_counts()
        axes[1, 1].pie(stock_status.values, labels=['En Stock', 'Rupture'], 
                      autopct='%1.1f%%', colors=['lightgreen', 'lightcoral'])
        axes[1, 1].set_title('Statut du Stock', fontweight='bold')
        
        plt.tight_layout()
        pdf.savefig(fig)
        plt.close()
    
    def create_price_analysis(self, pdf):
        """Crée la page d'analyse des prix"""
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('ANALYSE DES PRIX', fontsize=16, fontweight='bold')
        
        # Prix moyen par catégorie (top 15)
        avg_price_by_cat = self.df.groupby('category')['price'].mean().sort_values(ascending=False).head(15)
        axes[0, 0].barh(range(len(avg_price_by_cat)), avg_price_by_cat.values)
        axes[0, 0].set_yticks(range(len(avg_price_by_cat)))
        axes[0, 0].set_yticklabels(avg_price_by_cat.index)
        axes[0, 0].set_title('Prix Moyen par Catégorie (Top 15)', fontweight='bold')
        axes[0, 0].set_xlabel('Prix Moyen (£)')
        
        # Prix moyen par note
        avg_price_by_rating = self.df.groupby('rating')['price'].mean()
        axes[0, 1].plot(avg_price_by_rating.index, avg_price_by_rating.values, 
                       marker='o', linewidth=2, markersize=8)
        axes[0, 1].set_title('Prix Moyen par Note', fontweight='bold')
        axes[0, 1].set_xlabel('Note')
        axes[0, 1].set_ylabel('Prix Moyen (£)')
        axes[0, 1].grid(True, alpha=0.3)
        
        # Boxplot des prix par catégorie (top 10)
        top_cats = self.df['category'].value_counts().head(10).index
        top_cats_data = self.df[self.df['category'].isin(top_cats)]
        sns.boxplot(data=top_cats_data, x='price', y='category', ax=axes[1, 0])
        axes[1, 0].set_title('Distribution des Prix par Catégorie (Top 10)', fontweight='bold')
        axes[1, 0].set_xlabel('Prix (£)')
        
        # Heatmap prix par note et catégorie
        pivot_data = self.df.pivot_table(values='price', index='category', 
                                       columns='rating', aggfunc='mean').round(2)
        if not pivot_data.empty:
            im = axes[1, 1].imshow(pivot_data.fillna(0), cmap='YlOrRd', aspect='auto')
            axes[1, 1].set_title('Prix Moyen: Note × Catégorie', fontweight='bold')
            axes[1, 1].set_xlabel('Note')
            axes[1, 1].set_ylabel('Catégorie')
            plt.colorbar(im, ax=axes[1, 1])
        
        plt.tight_layout()
        pdf.savefig(fig)
        plt.close()
    
    def create_rating_analysis(self, pdf):
        """Crée la page d'analyse des ratings"""
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('ANALYSE DES NOTES', fontsize=16, fontweight='bold')
        
        # Distribution globale des ratings
        rating_dist = self.df['rating'].value_counts().sort_index()
        axes[0, 0].bar(rating_dist.index, rating_dist.values, color='gold', alpha=0.7)
        axes[0, 0].set_title('Distribution des Notes', fontweight='bold')
        axes[0, 0].set_xlabel('Note')
        axes[0, 0].set_ylabel('Nombre de Livres')
        
        # Note moyenne par catégorie
        avg_rating_by_cat = self.df.groupby('category')['rating'].mean().sort_values(ascending=False).head(15)
        axes[0, 1].barh(range(len(avg_rating_by_cat)), avg_rating_by_cat.values, color='lightgreen')
        axes[0, 1].set_yticks(range(len(avg_rating_by_cat)))
        axes[0, 1].set_yticklabels(avg_rating_by_cat.index)
        axes[0, 1].set_title('Note Moyenne par Catégorie (Top 15)', fontweight='bold')
        axes[0, 1].set_xlabel('Note Moyenne')
        
        # Relation prix/note
        sns.scatterplot(data=self.df, x='rating', y='price', alpha=0.6, ax=axes[1, 0])
        axes[1, 0].set_title('Relation Prix vs Note', fontweight='bold')
        axes[1, 0].set_xlabel('Note')
        axes[1, 0].set_ylabel('Prix (£)')
        
        # Heatmap de densité prix/note
        sns.kdeplot(data=self.df, x='rating', y='price', fill=True, cmap='Blues', ax=axes[1, 1])
        axes[1, 1].set_title('Densité Prix vs Note', fontweight='bold')
        axes[1, 1].set_xlabel('Note')
        axes[1, 1].set_ylabel('Prix (£)')
        
        plt.tight_layout()
        pdf.savefig(fig)
        plt.close()
    
    def create_stock_analysis(self, pdf):
        """Crée la page d'analyse du stock"""
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('ANALYSE DU STOCK', fontsize=16, fontweight='bold')
        
        # Rupture de stock par catégorie
        out_of_stock = self.df[~self.df['in_stock']]
        if not out_of_stock.empty:
            stock_by_cat = out_of_stock['category'].value_counts().head(10)
            axes[0, 0].bar(range(len(stock_by_cat)), stock_by_cat.values, color='lightcoral')
            axes[0, 0].set_xticks(range(len(stock_by_cat)))
            axes[0, 0].set_xticklabels(stock_by_cat.index, rotation=45)
            axes[0, 0].set_title('Rupture de Stock par Catégorie (Top 10)', fontweight='bold')
            axes[0, 0].set_ylabel('Nombre de Livres en Rupture')
        
        # Pourcentage de rupture par catégorie
        stock_percentage = self.df.groupby('category')['in_stock'].apply(
            lambda x: (1 - x.mean()) * 100
        ).sort_values(ascending=False).head(10)
        axes[0, 1].bar(range(len(stock_percentage)), stock_percentage.values, color='orange')
        axes[0, 1].set_xticks(range(len(stock_percentage)))
        axes[0, 1].set_xticklabels(stock_percentage.index, rotation=45)
        axes[0, 1].set_title('% de Rupture par Catégorie (Top 10)', fontweight='bold')
        axes[0, 1].set_ylabel('Pourcentage de Rupture (%)')
        
        # Prix des livres en rupture vs en stock
        in_stock_prices = self.df[self.df['in_stock']]['price']
        out_stock_prices = self.df[~self.df['in_stock']]['price']
        
        box_data = [in_stock_prices, out_stock_prices]
        axes[1, 0].boxplot(box_data, labels=['En Stock', 'Rupture'])
        axes[1, 0].set_title('Distribution des Prix: Stock vs Rupture', fontweight='bold')
        axes[1, 0].set_ylabel('Prix (£)')
        
        # Note des livres en rupture vs en stock
        in_stock_ratings = self.df[self.df['in_stock']]['rating']
        out_stock_ratings = self.df[~self.df['in_stock']]['rating']
        
        rating_data = [in_stock_ratings, out_stock_ratings]
        axes[1, 1].boxplot(rating_data, labels=['En Stock', 'Rupture'])
        axes[1, 1].set_title('Distribution des Notes: Stock vs Rupture', fontweight='bold')
        axes[1, 1].set_ylabel('Note')
        
        plt.tight_layout()
        pdf.savefig(fig)
        plt.close()
    
    def create_correlation_analysis(self, pdf):
        """Crée la page d'analyse des corrélations"""
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('ANALYSE DES CORRÉLATIONS', fontsize=16, fontweight='bold')
        
        # Matrice de corrélation
        numeric_df = self.df[['price', 'rating']]
        correlation_matrix = numeric_df.corr()
        
        im = axes[0, 0].imshow(correlation_matrix, cmap='coolwarm', vmin=-1, vmax=1)
        axes[0, 0].set_xticks(range(len(correlation_matrix.columns)))
        axes[0, 0].set_yticks(range(len(correlation_matrix.columns)))
        axes[0, 0].set_xticklabels(correlation_matrix.columns)
        axes[0, 0].set_yticklabels(correlation_matrix.columns)
        axes[0, 0].set_title('Matrice de Corrélation', fontweight='bold')
        
        # Ajouter les valeurs dans les cases
        for i in range(len(correlation_matrix.columns)):
            for j in range(len(correlation_matrix.columns)):
                axes[0, 0].text(j, i, f'{correlation_matrix.iloc[i, j]:.2f}', 
                               ha='center', va='center', color='white', fontweight='bold')
        
        # Corrélation par catégorie
        corr_by_cat = self.df.groupby('category').apply(
            lambda x: x['price'].corr(x['rating']) if len(x) > 1 else 0
        ).sort_values(ascending=False)
        
        # Prendre les 15 catégories avec la plus forte corrélation (positive ou négative)
        top_corr = corr_by_cat.head(8)
        bottom_corr = corr_by_cat.tail(7)
        combined_corr = pd.concat([top_corr, bottom_corr])
        
        colors = ['green' if x > 0 else 'red' for x in combined_corr]
        axes[0, 1].barh(range(len(combined_corr)), combined_corr.values, color=colors)
        axes[0, 1].set_yticks(range(len(combined_corr)))
        axes[0, 1].set_yticklabels(combined_corr.index)
        axes[0, 1].set_title('Corrélation Note/Prix par Catégorie', fontweight='bold')
        axes[0, 1].set_xlabel('Coefficient de Corrélation')
        
        # Scatter plot avec ligne de régression
        sns.regplot(data=self.df, x='rating', y='price', ax=axes[1, 0], 
                   scatter_kws={'alpha':0.5}, line_kws={'color':'red'})
        axes[1, 0].set_title('Régression: Prix vs Note', fontweight='bold')
        axes[1, 0].set_xlabel('Note')
        axes[1, 0].set_ylabel('Prix (£)')
        
        # Distribution résiduelle
        slope, intercept, r_value, p_value, std_err = stats.linregress(
            self.df['rating'], self.df['price']
        )
        predicted_prices = slope * self.df['rating'] + intercept
        residuals = self.df['price'] - predicted_prices
        
        axes[1, 1].hist(residuals, bins=30, alpha=0.7, color='purple', edgecolor='black')
        axes[1, 1].axvline(0, color='red', linestyle='--', linewidth=2)
        axes[1, 1].set_title('Distribution des Résidus', fontweight='bold')
        axes[1, 1].set_xlabel('Résidus')
        axes[1, 1].set_ylabel('Fréquence')
        
        # Ajouter des statistiques
        stats_text = f"R² = {r_value**2:.3f}\np-value = {p_value:.4f}"
        axes[1, 1].text(0.05, 0.95, stats_text, transform=axes[1, 1].transAxes, 
                       bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))
        
        plt.tight_layout()
        pdf.savefig(fig)
        plt.close()

class InteractiveVisualizations:
    def __init__(self, df):
        self.df = df
    
    def create_interactive_dashboard(self):
        """Crée un dashboard interactif complet"""
        
        # 1. Carte de chaleur interactive
        self.create_heatmap()
        
        # 2. Scatter plot interactif
        self.create_scatter_plot()
        
        # 3. Treemap des catégories
        self.create_treemap()
        
        # 4. Dashboard interactif
        self.create_comprehensive_dashboard()
    
    def create_heatmap(self):
        """Carte de chaleur prix/note/catégorie"""
        try:
            pivot_data = self.df.pivot_table(
                values='price', 
                index='category', 
                columns='rating', 
                aggfunc='mean'
            ).fillna(0)
            
            fig = px.imshow(
                pivot_data,
                title="Carte de Chaleur: Prix Moyen par Catégorie et Note",
                labels=dict(x="Note", y="Catégorie", color="Prix Moyen (£)"),
                color_continuous_scale="Viridis"
            )
            fig.show()
        except Exception as e:
            print(f"Erreur lors de la création de la heatmap: {e}")
    
    def create_scatter_plot(self):
        """Scatter plot interactif prix vs note"""
        try:
            fig = px.scatter(
                self.df, 
                x='rating', 
                y='price',
                color='category',
                size='price',
                hover_data=['title'],
                title="Relation Interactive: Prix vs Note par Catégorie",
                labels={'rating': 'Note', 'price': 'Prix (£)'}
            )
            fig.show()
        except Exception as e:
            print(f"Erreur lors de la création du scatter plot: {e}")
    
    def create_treemap(self):
        """Treemap des catégories"""
        try:
            category_stats = self.df.groupby('category').agg({
                'price': 'mean',
                'rating': 'mean',
                'title': 'count'
            }).reset_index()
            category_stats.columns = ['category', 'avg_price', 'avg_rating', 'book_count']
            
            fig = px.treemap(
                category_stats,
                path=['category'],
                values='book_count',
                color='avg_price',
                hover_data=['avg_rating'],
                title="Treemap des Catégories de Livres",
                color_continuous_scale='RdYlGn'
            )
            fig.show()
        except Exception as e:
            print(f"Erreur lors de la création du treemap: {e}")
    
    def create_comprehensive_dashboard(self):
        """Dashboard interactif complet"""
        try:
            fig = make_subplots(
                rows=2, cols=2,
                subplot_titles=(
                    'Distribution des Prix par Catégorie',
                    'Note Moyenne par Catégorie',
                    'Relation Prix vs Note',
                    'Statut de Stock par Catégorie'
                ),
                specs=[
                    [{"type": "box"}, {"type": "bar"}],
                    [{"type": "scatter"}, {"type": "bar"}]
                ]
            )
            
            # Boxplot des prix par catégorie (top 10)
            top_categories = self.df['category'].value_counts().head(10).index
            filtered_df = self.df[self.df['category'].isin(top_categories)]
            
            for i, category in enumerate(top_categories):
                category_prices = filtered_df[filtered_df['category'] == category]['price']
                fig.add_trace(
                    go.Box(y=category_prices, name=category, showlegend=False),
                    row=1, col=1
                )
            
            # Note moyenne par catégorie
            avg_rating_by_cat = self.df.groupby('category')['rating'].mean().sort_values(ascending=False).head(15)
            fig.add_trace(
                go.Bar(x=avg_rating_by_cat.values, y=avg_rating_by_cat.index, orientation='h'),
                row=1, col=2
            )
            
            # Scatter plot prix vs note
            fig.add_trace(
                go.Scatter(
                    x=self.df['rating'],
                    y=self.df['price'],
                    mode='markers',
                    marker=dict(
                        size=8,
                        color=self.df['price'],
                        colorscale='Viridis',
                        showscale=True
                    ),
                    text=self.df['title'],
                    hovertemplate='<b>%{text}</b><br>Note: %{x}<br>Prix: £%{y:.2f}<extra></extra>'
                ),
                row=2, col=1
            )
            
            # Stock par catégorie
            stock_by_cat = self.df.groupby('category')['in_stock'].mean().sort_values(ascending=False).head(15)
            fig.add_trace(
                go.Bar(x=stock_by_cat.values, y=stock_by_cat.index, orientation='h'),
                row=2, col=2
            )
            
            fig.update_layout(
                height=800,
                title_text="Dashboard Interactif d'Analyse du Marché Livresque",
                showlegend=False
            )
            
            fig.show()
        except Exception as e:
            print(f"Erreur lors de la création du dashboard: {e}")

class PriceAlertSystem:
    def __init__(self, df):
        self.df = df
        self.alerts = []
    
    def set_price_threshold_alerts(self, threshold_type='category', factor=1.5):
        """Définit des alertes basées sur des seuils de prix"""
        
        if threshold_type == 'category':
            # Alertes par catégorie (prix > 1.5x moyenne de la catégorie)
            category_avg = self.df.groupby('category')['price'].mean()
            
            for idx, book in self.df.iterrows():
                category_avg_price = category_avg[book['category']]
                if book['price'] > category_avg_price * factor:
                    self.alerts.append({
                        'type': 'HIGH_PRICE_CATEGORY',
                        'book': book['title'],
                        'category': book['category'],
                        'price': book['price'],
                        'threshold': category_avg_price * factor,
                        'message': f"Livre '{book['title']}' anormalement cher pour sa catégorie"
                    })
        
        elif threshold_type == 'rating':
            # Alertes par note (prix > 2x moyenne de la note)
            rating_avg = self.df.groupby('rating')['price'].mean()
            
            for idx, book in self.df.iterrows():
                rating_avg_price = rating_avg[book['rating']]
                if book['price'] > rating_avg_price * 2:
                    self.alerts.append({
                        'type': 'HIGH_PRICE_RATING',
                        'book': book['title'],
                        'rating': book['rating'],
                        'price': book['price'],
                        'threshold': rating_avg_price * 2,
                        'message': f"Livre '{book['title']}' anormalement cher pour sa note"
                    })
    
    def set_stock_alerts(self):
        """Alertes pour les ruptures de stock importantes"""
        out_of_stock_by_category = self.df[~self.df['in_stock']].groupby('category').size()
        total_by_category = self.df.groupby('category').size()
        out_of_stock_percentage = (out_of_stock_by_category / total_by_category * 100).fillna(0)
        
        for category, percentage in out_of_stock_percentage.items():
            if percentage > 20:  # Seuil de 20%
                self.alerts.append({
                    'type': 'HIGH_OUT_OF_STOCK',
                    'category': category,
                    'percentage': percentage,
                    'message': f"Catégorie '{category}': {percentage:.1f}% de rupture de stock"
                })
    
    def set_bargain_alerts(self):
        """Alertes pour les bonnes affaires"""
        # Livres bien notés à prix bas
        high_rated_books = self.df[self.df['rating'] >= 4]
        price_threshold = self.df['price'].quantile(0.25)  # Premier quartile
        
        for idx, book in high_rated_books.iterrows():
            if book['price'] <= price_threshold:
                self.alerts.append({
                    'type': 'BARGAIN',
                    'book': book['title'],
                    'rating': book['rating'],
                    'price': book['price'],
                    'message': f"BONNE AFFAIRE: '{book['title']}' - Note: {book['rating']}/5, Prix: £{book['price']:.2f}"
                })
    
    def generate_alert_report(self):
        """Génère un rapport d'alertes"""
        if not self.alerts:
            print("Aucune alerte générée.")
            return
        
        alert_df = pd.DataFrame(self.alerts)
        
        # Créer un graphique d'alertes
        fig, ax = plt.subplots(figsize=(12, 8))
        
        alert_types = alert_df['type'].value_counts()
        ax.bar(alert_types.index, alert_types.values, color=['red', 'orange', 'green'])
        ax.set_title('Distribution des Types d\'Alertes', fontweight='bold')
        ax.set_ylabel('Nombre d\'Alertes')
        
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.show()
        
        # Afficher les alertes détaillées
        print("=== RAPPORT D'ALERTES ===")
        for alert_type in alert_df['type'].unique():
            print(f"\n--- {alert_type} ---")
            type_alerts = alert_df[alert_df['type'] == alert_type]
            for _, alert in type_alerts.iterrows():
                print(f"• {alert['message']}")
        
        return alert_df

def advanced_correlation_analysis(df):
    """Analyse avancée de la corrélation note/prix"""
    
    print("=== ANALYSE AVANCÉE DE CORRÉLATION NOTE/PRIX ===\n")
    
    # Corrélation globale
    global_corr = df['price'].corr(df['rating'])
    print(f"Corrélation globale note/prix: {global_corr:.3f}")
    
    # Test de significativité
    corr_test = stats.pearsonr(df['price'], df['rating'])
    print(f"P-value: {corr_test.pvalue:.4f}")
    print(f"Significatif (p < 0.05): {corr_test.pvalue < 0.05}")
    
    # Corrélation par catégorie
    print("\n--- Corrélation par Catégorie ---")
    corr_by_category = df.groupby('category').apply(
        lambda x: x['price'].corr(x['rating']) if len(x) > 1 else 0
    ).sort_values(ascending=False)
    
    for category, corr in corr_by_category.head(10).items():
        print(f"{category:30} : {corr:6.3f}")
    
    # Analyse de régression
    print("\n--- Analyse de Régression ---")
    X = df['rating']
    y = df['price']
    
    slope, intercept, r_value, p_value, std_err = stats.linregress(X, y)
    
    print(f"Pente (slope): {slope:.3f}")
    print(f"Ordonnée à l'origine (intercept): {intercept:.3f}")
    print(f"Coefficient de détermination (R²): {r_value**2:.3f}")
    print(f"Erreur standard: {std_err:.3f}")
    
    # Visualisation de la régression
    plt.figure(figsize=(12, 8))
    
    plt.subplot(2, 2, 1)
    plt.scatter(X, y, alpha=0.5)
    plt.plot(X, slope * X + intercept, color='red', linewidth=2)
    plt.xlabel('Note')
    plt.ylabel('Prix (£)')
    plt.title('Régression Linéaire: Prix vs Note')
    
    plt.subplot(2, 2, 2)
    residuals = y - (slope * X + intercept)
    plt.scatter(X, residuals, alpha=0.5)
    plt.axhline(y=0, color='red', linestyle='--')
    plt.xlabel('Note')
    plt.ylabel('Résidus')
    plt.title('Analyse des Résidus')
    
    plt.subplot(2, 2, 3)
    plt.hist(residuals, bins=30, alpha=0.7, edgecolor='black')
    plt.xlabel('Résidus')
    plt.ylabel('Fréquence')
    plt.title('Distribution des Résidus')
    
    plt.subplot(2, 2, 4)
    stats.probplot(residuals, dist="norm", plot=plt)
    plt.title('Q-Q Plot des Résidus')
    
    plt.tight_layout()
    plt.show()
    
    return {
        'global_correlation': global_corr,
        'p_value': corr_test.pvalue,
        'correlation_by_category': corr_by_category,
        'regression_stats': {
            'slope': slope,
            'intercept': intercept,
            'r_squared': r_value**2,
            'std_err': std_err
        }
    }

def generate_final_summary(analysis, price_stats, trends, stock_stats, rating_analysis, correlation):
    """Génère un résumé synthétique final"""
    
    print("=" * 80)
    print("RAPPORT SYNTHÉTIQUE D'ANALYSE DU MARCHÉ LIVRESQUE")
    print("=" * 80)
    
    print(f"\n📊 DONNÉES GÉNÉRALES")
    print(f"   • Total de livres analysés: {len(analysis.df):,}")
    print(f"   • Nombre de catégories: {analysis.df['category'].nunique()}")
    print(f"   • Prix moyen global: £{analysis.df['price'].mean():.2f}")
    print(f"   • Note moyenne globale: {analysis.df['rating'].mean():.1f}/5")
    
    print(f"\n💰 ANALYSE DES PRIX")
    print(f"   • Prix minimum: £{analysis.df['price'].min():.2f}")
    print(f"   • Prix maximum: £{analysis.df['price'].max():.2f}")
    print(f"   • Écart-type des prix: £{analysis.df['price'].std():.2f}")
    
    print(f"\n⭐ ANALYSE DES NOTES")
    for rating, count in rating_analysis['distribution'].items():
        percentage = (count / len(analysis.df)) * 100
        print(f"   • Note {rating}: {count} livres ({percentage:.1f}%)")
    
    print(f"\n📦 ANALYSE DU STOCK")
    print(f"   • Livres en rupture: {stock_stats['total_out_of_stock']}")
    print(f"   • Taux de rupture: {stock_stats['percentage_out_of_stock']:.1f}%")
    
    print(f"\n🔗 CORRÉLATION NOTE/PRIX")
    print(f"   • Coefficient de corrélation: {correlation['global_correlation']:.3f}")
    print(f"   • Significativité statistique: {correlation['is_significant']}")
    
    print(f"\n🎯 RECOMMANDATIONS STRATÉGIQUES")
    
    if correlation['global_correlation'] > 0.1:
        print("   • 💡 Les livres mieux notés tendent à être plus chers - stratégie de prix premium justifiée")
    else:
        print("   • 💡 Peu de lien entre note et prix - opportunité de repositionnement tarifaire")
    
    if stock_stats['percentage_out_of_stock'] > 10:
        print("   • ⚠️  Taux de rupture élevé - revoir la gestion des stocks")
    else:
        print("   • ✅ Bon niveau de disponibilité des stocks")
    
    # Catégorie la plus prometteuse
    best_category = rating_analysis['avg_rating_by_category'].idxmax()
    best_rating = rating_analysis['avg_rating_by_category'].max()
    print(f"   • 🏆 Catégorie la mieux notée: '{best_category}' ({best_rating:.1f}/5)")
    
    print(f"\n" + "=" * 80)

# =============================================================================
# EXÉCUTION PRINCIPALE
# =============================================================================

def main():
    """Fonction principale d'exécution"""
    
    print("🚀 DÉMARRAGE DE L'ANALYSE DU MARCHÉ LIVRESQUE")
    print("=" * 50)
    
    # Étape 1: Scraping des données
    print("\n1. SCRAPING DES DONNÉES...")
    analyzer = BooksToScrapeAnalyzer()
    analyzer.scrape_all_books()
    df = analyzer.create_dataframe()
    
    if df.empty:
        print("❌ Aucune donnée récupérée. Vérifiez votre connexion internet.")
        return
    
    print(f"✅ {len(df)} livres scrapés avec succès!")
    
    # Étape 2: Analyses de base
    print("\n2. ANALYSES STATISTIQUES...")
    analysis = BooksAnalysis(df)
    
    # Calcul des différentes métriques
    price_stats = analysis.calculate_price_stats_by_rating_category()
    trends = analysis.identify_price_trends()
    stock_stats = analysis.detect_out_of_stock_books()
    rating_analysis = analysis.analyze_rating_distribution()
    correlation = analysis.calculate_correlation_price_rating()
    
    # Étape 3: Génération du rapport PDF
    print("\n3. GÉNÉRATION DU RAPPORT PDF...")
    pdf_generator = PDFReportGenerator(analysis)
    pdf_generator.generate_report()
    
    # Étape 4: Visualisations interactives
    print("\n4. CRÉATION DES VISUALISATIONS INTERACTIVES...")
    viz = InteractiveVisualizations(df)
    viz.create_interactive_dashboard()
    
    # Étape 5: Système d'alertes
    print("\n5. CONFIGURATION DU SYSTÈME D'ALERTES...")
    alert_system = PriceAlertSystem(df)
    alert_system.set_price_threshold_alerts('category', 1.5)
    alert_system.set_price_threshold_alerts('rating', 2)
    alert_system.set_stock_alerts()
    alert_system.set_bargain_alerts()
    alert_report = alert_system.generate_alert_report()
    
    # Étape 6: Analyse de corrélation avancée
    print("\n6. ANALYSE DE CORRÉLATION AVANCÉE...")
    advanced_corr_results = advanced_correlation_analysis(df)
    
    # Étape 7: Résumé final
    print("\n7. GÉNÉRATION DU RAPPORT FINAL...")
    generate_final_summary(analysis, price_stats, trends, stock_stats, rating_analysis, correlation)
    
    print("\n🎉 ANALYSE TERMINÉE AVEC SUCCÈS!")
    print("📊 Rapport PDF généré: rapport_analyse_livres.pdf")
    print("📈 Visualisations interactives créées")
    print("⚠️  Système d'alertes configuré")
    print("🔗 Analyse de corrélation complétée")

# Exécution du programme
if __name__ == "__main__":
    main()