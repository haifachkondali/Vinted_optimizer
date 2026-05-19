"""
Wrapper de scraping avec fallback.

Essaie d'abord l'API v2, puis fallback sur vinted_scraper package.
"""

import logging
from typing import List, Dict, Any
from .scraper_api_v2 import VintedAPIv2, scrape_seller_api_v2
from .models import ItemInput

logger = logging.getLogger(__name__)


class VintedScraperWithFallback:
    """
    Scraper Vinted avec fallback automatique.
    
    1. Essaie d'abord l'API v2 (cloudscraper)
    2. Si ça échoue, fallback sur vinted_scraper package
    """
    
    def __init__(self, country: str = "fr"):
        self.country = country
        self.api_v2 = None
        self.fallback_available = False
        
        # Essayer de charger l'API v2
        try:
            self.api_v2 = VintedAPIv2(country=country)
            logger.info("✅ API v2 disponible")
        except Exception as e:
            logger.warning(f"⚠️  API v2 non disponible: {e}")
        
        # Vérifier si vinted_scraper package est disponible
        try:
            from vinted_scraper import VintedScraper
            self.fallback_available = True
            logger.info("✅ Fallback (vinted_scraper) disponible")
        except ImportError:
            logger.warning("⚠️  Fallback non disponible (pip install vinted_scraper)")
    
    def scrape_seller(self, seller_id: int, max_items: int = 50, country_code: str = "fr") -> Dict[str, Any]:
        """
        Scrape un vendeur avec fallback automatique.
        
        Args:
            seller_id: ID du vendeur
            max_items: Nombre max d'articles
            country_code: Code du pays (fr, be, etc.)
            
        Returns:
            Dict avec user et items
        """
        
        # 1️⃣  Essayer l'API v2
        if self.api_v2:
            logger.info(f"🔄 Tentative API v2 pour seller_id {seller_id}...")
            try:
                result = self.api_v2.scrape_seller(seller_id, max_items)
                if result and result.get('items'):
                    logger.info(f"✅ API v2 réussie: {len(result['items'])} articles")
                    return result
            except Exception as e:
                logger.warning(f"❌ API v2 échouée: {e}")
        
        # 2️⃣  Fallback sur vinted_scraper package
        if self.fallback_available:
            logger.info(f"🔄 Fallback sur vinted_scraper pour seller_id {seller_id}...")
            try:
                from vinted_scraper import VintedScraper
                
                scraper = VintedScraper(country=country_code)
                items = scraper.search_by_user_id(str(seller_id))
                
                if items:
                    logger.info(f"✅ Fallback réussi: {len(items)} articles trouvés")
                    
                    # Convertir en format compatible
                    return {
                        'user': {
                            'id': seller_id,
                            'login': f'user_{seller_id}',
                        },
                        'items': items,
                        'item_count': len(items),
                        'scraped_at': None,
                        'method': 'vinted_scraper_package'
                    }
            except Exception as e:
                logger.error(f"❌ Fallback aussi échoué: {e}")
        
        logger.error("❌ Tous les scrapers ont échoué")
        return {}
    
    def get_user_by_id(self, user_id: int) -> Dict[str, Any] | None:
        """Récupère infos utilisateur avec fallback."""
        
        if self.api_v2:
            try:
                user = self.api_v2.get_user_by_id(user_id)
                if user:
                    return user
            except Exception as e:
                logger.warning(f"API v2 échouée pour user: {e}")
        
        logger.error("Impossible de récupérer l'utilisateur")
        return None


def scrape_with_fallback(seller_id: int, max_items: int = 50, country: str = "fr") -> List[ItemInput]:
    """
    Scrape un vendeur avec fallback automatique.
    
    Args:
        seller_id: ID du vendeur Vinted
        max_items: Nombre d'articles à récupérer
        country: Code pays
        
    Returns:
        Liste d'objets ItemInput
    """
    scraper = VintedScraperWithFallback(country=country)
    result = scraper.scrape_seller(seller_id, max_items, country)
    
    if result and result.get('items'):
        items = result['items']
        # Si ce sont des objets ItemInput, les retourner directement
        if items and hasattr(items[0], 'title'):
            return items
        # Sinon retourner une liste vide (les items bruts nécessitent conversion)
        return []
    
    return []


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    seller_id = 161248650
    print(f"\n🔄 Scraping seller {seller_id} avec fallback...")
    
    scraper = VintedScraperWithFallback("fr")
    result = scraper.scrape_seller(seller_id, max_items=10)
    
    if result:
        print(f"✅ Scrape réussi!")
        print(f"   Vendeur: {result['user'].get('login')}")
        print(f"   Articles: {result['item_count']}")
    else:
        print("❌ Aucune donnée")
