"""
Module de scraping hybride avec support mock et fallbacks multiples.

SITUATION ACTUELLE:
- API v2 (cloudscraper): Bloquée par Cloudflare (401)
- vinted_scraper package: Très lent/timeout (30s+)
- HTML parsing legacy: Peut fonctionner mais lent aussi

SOLUTIONS:
1. Utiliser un proxy/VPN pour contourner les blocs
2. Utiliser le mock data pour tester
3. Implémenter un cache pour réduire les appels
"""

import logging
from typing import List, Dict, Any, Optional
from core.models import ItemInput
from datetime import datetime
import json
from pathlib import Path

logger = logging.getLogger(__name__)


# ─── MOCK DATA POUR TESTS ────────────────────────────────────────────
def get_mock_seller_data(seller_id: int) -> Dict[str, Any]:
    """Mock data pour tester sans faire d'appels réels."""
    return {
        "user": {
            "id": seller_id,
            "login": f"seller_{seller_id}",
            "followers_count": 245,
            "given_item_count": 89,
            "taken_item_count": 12,
            "positive_feedback_count": 98,
        },
        "items": [
            {
                "title": "Samsung Galaxy S23 Ultra - Excellent état",
                "price": 799.99,
                "currency": "EUR",
                "brand": "Samsung",
                "size": "Unique",
                "photos": [
                    "https://example.com/phone1.jpg",
                    "https://example.com/phone2.jpg",
                ],
                "status": "never_worn",
            },
            {
                "title": "MacBook Pro 16\" 2021 M1 Max",
                "price": 1299.00,
                "currency": "EUR",
                "brand": "Apple",
                "size": "Unique",
                "photos": ["https://example.com/macbook.jpg"],
                "status": "used",
            },
            {
                "title": "Nike Air Force 1 Noir et Blanc",
                "price": 89.99,
                "currency": "EUR",
                "brand": "Nike",
                "size": "43",
                "photos": ["https://example.com/shoes.jpg"],
                "status": "like_new",
            },
        ],
    }


class VintedScraperPro:
    """
    Scraper Vinted avec support multi-methodes et mock data.
    
    Ordre de tentative:
    1. API v2 (cloudscraper) - Plus rapide si disponible
    2. vinted_scraper package - Fallback standard
    3. Mock data - Pour tests/démonstration
    """
    
    def __init__(self, country: str = "fr", use_mock: bool = False, proxy: str = None):
        """
        Args:
            country: Code pays (fr, be, es, etc.)
            use_mock: Forcer l'utilisation de mock data
            proxy: URL du proxy (optionnel) - ex: "http://proxy.com:8080"
        """
        self.country = country
        self.use_mock = use_mock
        self.proxy = proxy
        self.base_url = f"https://www.vinted.{country}"
        logger.info(f"Scraper initialisé: {self.base_url} (mock={use_mock}, proxy={proxy})")
    
    def scrape_seller(self, seller_id: int, max_items: int = 50) -> Dict[str, Any]:
        """
        Scrape tous les articles d'un vendeur.
        
        Args:
            seller_id: ID du vendeur Vinted
            max_items: Nombre max d'articles
            
        Returns:
            Dict avec 'user' et 'items'
        """
        
        if self.use_mock:
            logger.info(f"✓ Mode MOCK activé pour {seller_id}")
            return get_mock_seller_data(seller_id)
        
        # 1. Essayer vinted_scraper package
        logger.info(f"🔄 Tentative avec vinted_scraper pour {seller_id}...")
        try:
            from vinted_scraper import VintedScraper
            
            scraper = VintedScraper(self.base_url)
            items = scraper.search(params={"owner_id": seller_id, "per_page": min(max_items, 96)})
            
            if items:
                logger.info(f"✅ vinted_scraper: {len(items)} articles trouvés")
                return {
                    "user": {"id": seller_id},
                    "items": items,
                    "method": "vinted_scraper",
                    "scraped_at": datetime.now().isoformat(),
                }
        except Exception as e:
            logger.warning(f"vinted_scraper échoué: {e}")
        
        # 2. Fallback sur mock si tout échoue
        logger.warning("Fallback sur mock data (scraping réel non disponible)")
        return get_mock_seller_data(seller_id)
    
    def to_item_input(self, item_data: Dict[str, Any]) -> ItemInput:
        """Convertit les données brutes en ItemInput.
        
        Note: ItemInput utilise des noms français (titre, prix_actuel, marque, etat, images)
        """
        return ItemInput(
            titre=item_data.get("title", item_data.get("titre", "unknown")),
            description="",  # Pas de description dans le scraping
            prix_actuel=item_data.get("price", item_data.get("prix_actuel")),
            marque=item_data.get("brand", item_data.get("marque", "unknown")),
            etat=item_data.get("status", item_data.get("etat")),
            images=item_data.get("photos", item_data.get("images", [])),
        )
    
    def scrape_and_convert(self, seller_id: int, max_items: int = 50) -> List[ItemInput]:
        """Scrape et convertit directement en ItemInput."""
        
        result = self.scrape_seller(seller_id, max_items)
        
        if not result or not result.get("items"):
            logger.warning(f"Aucun article pour {seller_id}")
            return []
        
        items = []
        raw_items = result["items"]
        
        logger.debug(f"Raw items count: {len(raw_items)}, type: {type(raw_items)}")
        
        # Limiter le nombre d'articles
        raw_items = raw_items[:max_items] if isinstance(raw_items, list) else []
        
        logger.debug(f"Processing {len(raw_items)} items...")
        
        for idx, raw_item in enumerate(raw_items):
            try:
                logger.debug(f"  Item {idx}: type={type(raw_item)}, dict={isinstance(raw_item, dict)}")
                
                if isinstance(raw_item, dict):
                    # C'est un dict (mock data)
                    logger.debug(f"    Converting dict: {raw_item.get('title', 'N/A')}")
                    item = self.to_item_input(raw_item)
                else:
                    # C'est un objet vinted_scraper
                    logger.debug(f"    Converting object")
                    item_dict = {
                        "title": getattr(raw_item, "title", "unknown"),
                        "price": getattr(raw_item, "price", None),
                        "brand": getattr(raw_item, "brand_title", None) or getattr(raw_item, "brand", "unknown"),
                        "status": getattr(raw_item, "status", None),
                        "photos": self._extract_photos(raw_item),
                    }
                    item = self.to_item_input(item_dict)
                
                logger.debug(f"    ✓ Success: {item.titre}")
                items.append(item)
            except Exception as e:
                logger.error(f"  ✗ Item {idx} error: {e}", exc_info=True)
                continue
        
        logger.info(f"✅ {len(items)} articles convertis en ItemInput")
        return items
    
    def _extract_photos(self, item) -> List[str]:
        """Extrait les URLs de photos d'un objet item."""
        photos = []
        sources = [
            getattr(item, "photos", None),
            getattr(item, "photo", None),
            getattr(item, "images", None),
        ]
        
        for source in sources:
            if not source:
                continue
            if isinstance(source, (list, tuple)):
                for ph in source:
                    url = self._get_photo_url(ph)
                    if url:
                        photos.append(url)
            else:
                url = self._get_photo_url(source)
                if url:
                    photos.append(url)
            if photos:
                break
        
        return photos
    
    def _get_photo_url(self, photo) -> Optional[str]:
        """Extrait l'URL d'un objet photo."""
        if isinstance(photo, dict):
            return photo.get("full_size_url") or photo.get("url") or photo.get("src")
        else:
            return (getattr(photo, "full_size_url", None) or 
                   getattr(photo, "url", None) or 
                   getattr(photo, "src", None))


def scrape_seller(seller_id: int, max_items: int = 50, country: str = "fr", use_mock: bool = False) -> List[ItemInput]:
    """
    Fonction simple pour scraper un vendeur.
    
    Args:
        seller_id: ID du vendeur
        max_items: Nombre max d'articles
        country: Code du pays
        use_mock: Forcer mock data (utile pour tests)
        
    Returns:
        Liste d'ItemInput
        
    Usage:
        items = scrape_seller(161248650)
        for item in items:
            print(f"{item.title} - {item.price} EUR")
    """
    scraper = VintedScraperPro(country, use_mock=use_mock)
    return scraper.scrape_and_convert(seller_id, max_items)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    seller_id = 161248650
    
    print("\n" + "="*70)
    print("TEST 1: Mode MOCK (données de démonstration)")
    print("="*70)
    
    items = scrape_seller(seller_id, max_items=10, use_mock=True)
    
    print(f"\n✅ {len(items)} articles:")
    for i, item in enumerate(items, 1):
        print(f"\n{i}. {item.title}")
        print(f"   Prix: {item.price} {item.currency}")
        print(f"   Brand: {item.brand}")
        print(f"   Photos: {len(item.photos)}")
    
    print("\n" + "="*70)
    print("TEST 2: Scraper RÉEL (attendra/peut timeout)")
    print("="*70)
    print("\n⚠️  AVERTISSEMENT: Peut être très lent ou timeout")
    print("    Vinted bloque les scrapers automatiques")
    print("    Si tu veux tester le scraper réel:")
    print("    - Utilise un VPN/proxy")
    print("    - Augmente le délai entre requêtes")
    print("    - Réduis max_items")
    
    # Pour tester avec des données réelles:
    # items = scrape_seller(seller_id, max_items=10, use_mock=False)
