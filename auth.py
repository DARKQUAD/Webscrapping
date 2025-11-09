import sys
import os
import unittest
import logging
import tempfile
import json

# Ajoute le répertoire courant au path Python
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from quotes_scraper import QuotesScraper

class TestQuotesScraper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Configure le logging pour les tests
        logging.basicConfig(level=logging.INFO)
        cls.logger = logging.getLogger(__name__)

    def setUp(self):
        self.scraper = QuotesScraper()
        # Credentials sécurisés via env (le site accepte n'importe quels credentials pour test)
        self.test_username = os.environ.get('QUOTES_USERNAME', 'testuser')
        self.test_password = os.environ.get('QUOTES_PASSWORD', 'testpass')

    def tearDown(self):
        self.scraper.close()

    def test_authentication(self):
        """Test l'authentification complète, accès au contenu protégé et logout"""
        self.logger.info("🧪 Test d'authentification...")
        success = self.scraper.login(self.test_username, self.test_password)
        self.assertTrue(success, "Échec de l'authentification")

        # Test de récupération de contenu protégé (assume que get_protected_content gère les tokens/cookies)
        quotes = self.scraper.get_protected_content()
        self.assertTrue(quotes, "Échec de la récupération des citations")
        self.logger.info(f"✅ Récupération de {len(quotes)} citations réussie")

        # Test de déconnexion automatisée
        logout_success = self.scraper.logout()
        self.assertTrue(logout_success, "Échec de la déconnexion")

    def test_session_persistence(self):
        """Test la persistance de session avec fichier temporaire"""
        self.logger.info("\n🧪 Test de persistance de session...")
        
        # Simule une authentification
        self.scraper.login(self.test_username, self.test_password)
        self.scraper.session.cookies.set('test_cookie', 'test_value')  # Simulation de cookie/token

        # Utilise un fichier temporaire pour plus d'efficacité et propreté
        with tempfile.NamedTemporaryFile(delete=False, suffix='.json') as temp_file:
            session_file = temp_file.name

        try:
            save_success = self.scraper.save_session(session_file)
            self.assertTrue(save_success, "Échec de la sauvegarde de session")

            # Charge la session dans une nouvelle instance
            scraper2 = QuotesScraper()
            load_success = scraper2.load_session(session_file)
            self.assertTrue(load_success, "Échec du chargement de session")
            self.assertTrue(scraper2.is_authenticated, "Session non authentifiée après chargement")
            self.logger.info(f"🔐 Authentifié après chargement: {scraper2.is_authenticated}")

        finally:
            # Nettoyage automatique
            if os.path.exists(session_file):
                os.remove(session_file)
                self.logger.info("✅ Fichier de session temporaire nettoyé")
            scraper2.close()

    def test_session_refresh(self):
        """Test le refresh automatique de session (assume méthode refresh_session dans QuotesScraper)"""
        self.logger.info("\n🧪 Test de refresh de session...")
        
        # Authentification initiale
        self.scraper.login(self.test_username, self.test_password)
        
        # Simule une expiration de session (efface cookies/tokens)
        self.scraper.session.cookies.clear()
        self.scraper.is_authenticated = False
        
        # Test du refresh automatique (devrait reloguer et rafraîchir la session)
        refresh_success = self.scraper.refresh_session(self.test_username, self.test_password)
        self.assertTrue(refresh_success, "Échec du refresh de session")
        
        # Vérifie l'accès au contenu après refresh
        quotes = self.scraper.get_protected_content()
        self.assertTrue(quotes, "Échec de l'accès au contenu après refresh")
        self.logger.info("✅ Refresh de session et accès au contenu réussis")

if __name__ == "__main__":
    print("🚀 LANCEMENT DES TESTS")
    print("=" * 50)
    unittest.main(verbosity=2)
    print("\n" + "=" * 50)
    print("✅ TOUS LES TESTS TERMINÉS")