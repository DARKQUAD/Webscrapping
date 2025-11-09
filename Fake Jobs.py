import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
from datetime import datetime
from urllib.parse import urljoin, urlparse
import argparse
import hashlib
import csv
from collections import Counter
import sys

class FakeJobsScraper:
    def __init__(self):
        self.base_url = "https://realpython.github.io/fake-jobs/"
        self.jobs_data = []
        self.seen_jobs = set()
        
    def clean_date(self, date_string):
        """Nettoie et standardise les dates"""
        try:
            # Supprimer les espaces superflus
            date_string = date_string.strip()
            
            # Convertir les dates au format standard
            if re.search(r'\d{1,2}/\d{1,2}/\d{4}', date_string):
                # Format MM/DD/YYYY
                date_obj = datetime.strptime(date_string, '%m/%d/%Y')
            elif re.search(r'\w+ \d{1,2}, \d{4}', date_string):
                # Format "Month DD, YYYY"
                date_obj = datetime.strptime(date_string, '%B %d, %Y')
            else:
                # Essayer d'autres formats courants
                for fmt in ['%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y']:
                    try:
                        date_obj = datetime.strptime(date_string, fmt)
                        break
                    except ValueError:
                        continue
                else:
                    return date_string  # Retourner la date originale si aucun format ne correspond
            
            return date_obj.strftime('%Y-%m-%d')
        except Exception as e:
            print(f"Erreur de conversion de date: {date_string} - {e}")
            return date_string
    
    def validate_url(self, url):
        """Valide les URLs d'application"""
        if not url:
            return False
        
        parsed = urlparse(url)
        if not parsed.scheme:
            return False
        
        # Vérifier les domaines courants pour les applications
        valid_domains = ['http', 'https', 'mailto']
        if parsed.scheme not in valid_domains:
            return False
            
        return True
    
    def generate_job_hash(self, job_title, company, location):
        """Génère un hash unique pour détecter les doublons"""
        job_string = f"{job_title}_{company}_{location}".lower().strip()
        return hashlib.md5(job_string.encode()).hexdigest()
    
    def extract_jobs(self):
        """Extrait toutes les offres d'emploi contenant 'Python'"""
        try:
            response = requests.get(self.base_url)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            job_cards = soup.find_all('div', class_='card-content')
            
            python_jobs = []
            
            for card in job_cards:
                title_element = card.find('h2', class_='title')
                if not title_element:
                    continue
                    
                title = title_element.text.strip()
                
                # Filtrer uniquement les offres contenant "Python"
                if 'python' not in title.lower():
                    continue
                
                # Extraire les informations de l'offre
                company = card.find('h3', class_='company')
                company = company.text.strip() if company else "Non spécifié"
                
                location = card.find('p', class_='location')
                location = location.text.strip() if location else "Non spécifié"
                
                date_element = card.find('time')
                date = date_element.text.strip() if date_element else "Non spécifié"
                date = self.clean_date(date)
                
                # Extraire le lien d'application
                footer = card.find_parent('div', class_='card').find('footer', class_='card-footer')
                apply_links = []
                if footer:
                    for link in footer.find_all('a', class_='card-footer-item'):
                        if 'apply' in link.text.lower():
                            apply_url = urljoin(self.base_url, link.get('href'))
                            if self.validate_url(apply_url):
                                apply_links.append(apply_url)
                
                # Détection des doublons
                job_hash = self.generate_job_hash(title, company, location)
                if job_hash in self.seen_jobs:
                    continue
                self.seen_jobs.add(job_hash)
                
                # Déterminer le type de contrat
                contract_type = "Non spécifié"
                title_lower = title.lower()
                if any(word in title_lower for word in ['full', 'full-time', 'temps plein']):
                    contract_type = "Temps plein"
                elif any(word in title_lower for word in ['part', 'part-time', 'temps partiel']):
                    contract_type = "Temps partiel"
                elif any(word in title_lower for word in ['contract', 'contractor', 'freelance']):
                    contract_type = "Contractuel"
                elif any(word in title_lower for word in ['intern', 'stage', 'internship']):
                    contract_type = "Stage"
                
                job_data = {
                    'titre': title,
                    'entreprise': company,
                    'localisation': location,
                    'date_publication': date,
                    'type_contrat': contract_type,
                    'liens_application': '; '.join(apply_links),
                    'nombre_liens': len(apply_links)
                }
                
                python_jobs.append(job_data)
            
            self.jobs_data = python_jobs
            return python_jobs
            
        except requests.RequestException as e:
            print(f"Erreur lors de la récupération des données: {e}")
            return []
    
    def generate_statistics(self):
        """Génère des statistiques par ville et type de contrat"""
        if not self.jobs_data:
            return {}
        
        stats = {
            'total_offres': len(self.jobs_data),
            'par_ville': Counter(job['localisation'] for job in self.jobs_data),
            'par_contrat': Counter(job['type_contrat'] for job in self.jobs_data),
            'offres_avec_liens': sum(1 for job in self.jobs_data if job['nombre_liens'] > 0)
        }
        
        return stats
    
    def apply_filters(self, contract_type=None, location=None, min_links=None):
        """Applique des filtres dynamiques sur les données"""
        filtered_jobs = self.jobs_data.copy()
        
        if contract_type and contract_type != "all":
            filtered_jobs = [job for job in filtered_jobs 
                           if contract_type.lower() in job['type_contrat'].lower()]
        
        if location and location != "all":
            filtered_jobs = [job for job in filtered_jobs 
                           if location.lower() in job['localisation'].lower()]
        
        if min_links is not None:
            filtered_jobs = [job for job in filtered_jobs 
                           if job['nombre_liens'] >= min_links]
        
        return filtered_jobs
    
    def save_to_csv(self, filename='offres_python.csv', jobs_list=None):
        """Sauvegarde les données en CSV avec encodage UTF-8"""
        if jobs_list is None:
            jobs_list = self.jobs_data
        
        if not jobs_list:
            print("Aucune donnée à sauvegarder.")
            return False
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['titre', 'entreprise', 'localisation', 'date_publication', 
                            'type_contrat', 'liens_application', 'nombre_liens']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                for job in jobs_list:
                    writer.writerow(job)
            
            print(f"Données sauvegardées dans {filename} ({len(jobs_list)} offres)")
            return True
            
        except Exception as e:
            print(f"Erreur lors de la sauvegarde: {e}")
            return False

def main():
    parser = argparse.ArgumentParser(description='Scraper d\'offres d\'emploi Python - Fake Jobs')
    parser.add_argument('--contrat', type=str, default='all', 
                       help='Filtrer par type de contrat (all, temps plein, temps partiel, etc.)')
    parser.add_argument('--ville', type=str, default='all', 
                       help='Filtrer par ville')
    parser.add_argument('--min-liens', type=int, default=0,
                       help='Nombre minimum de liens d\'application')
    parser.add_argument('--statistiques', action='store_true',
                       help='Afficher les statistiques')
    parser.add_argument('--sauvegarder', type=str, 
                       help='Nom du fichier de sauvegarde CSV')
    
    args = parser.parse_args()
    
    # Initialiser et exécuter le scraper
    scraper = FakeJobsScraper()
    
    print("🔍 Extraction des offres d'emploi Python...")
    jobs = scraper.extract_jobs()
    
    if not jobs:
        print("❌ Aucune offre trouvée ou erreur d'extraction.")
        return
    
    print(f"✅ {len(jobs)} offres Python trouvées.")
    
    # Appliquer les filtres
    filtered_jobs = scraper.apply_filters(
        contract_type=args.contrat,
        location=args.ville,
        min_links=args.min_liens
    )
    
    # Afficher les résultats filtrés
    print(f"\n📊 Résultats après filtrage: {len(filtered_jobs)} offres")
    for i, job in enumerate(filtered_jobs, 1):
        print(f"{i}. {job['titre']} - {job['entreprise']}")
        print(f"   📍 {job['localisation']} | 📝 {job['type_contrat']}")
        print(f"   📅 {job['date_publication']} | 🔗 {job['nombre_liens']} lien(s)")
        print()
    
    # Générer et afficher les statistiques
    if args.statistiques:
        stats = scraper.generate_statistics()
        print("\n📈 STATISTIQUES:")
        print(f"Total d'offres: {stats['total_offres']}")
        print(f"Offres avec liens: {stats['offres_avec_liens']}")
        
        print("\n🏙️  Répartition par ville:")
        for ville, count in stats['par_ville'].most_common():
            print(f"  {ville}: {count} offres")
        
        print("\n📋 Répartition par type de contrat:")
        for contrat, count in stats['par_contrat'].most_common():
            print(f"  {contrat}: {count} offres")
    
    # Sauvegarder les données
    save_filename = args.sauvegarder or 'offres_python.csv'
    if scraper.save_to_csv(save_filename, filtered_jobs):
        print(f"\n💾 Fichier sauvegardé: {save_filename}")

if __name__ == "__main__":
    main()