"""
Scraper Vinted v2 basé sur l'API Vinted directe avec cloudscraper.
Inspiré par https://github.com/Gertje823/Vinted-Scraper

Amélioration de l'approche actuelle :
- API directe au lieu de HTML parsing
- Gestion des rate limits automatique
- Pagination complète
- Stockage structuré
"""

from __future__ import annotations
import sys
import time
import logging
import json
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime

try:
    import cloudscraper
except ImportError:
    cloudscraper = None

from .models import ItemInput

# ─── Configuration logging ────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VintedAPIv2:
    """Scraper Vinted utilisant l'API officielle avec protection Cloudflare."""
    
    def __init__(self, country: str = "fr"):
        """
        Initialise le scraper.
        
        Args:
            country: Code pays (fr, be, es, de, it, nl, etc.)
        """
        if cloudscraper is None:
            raise ImportError("cloudscraper non installé. Lance: pip install cloudscraper>=1.2.71")
        
        self.country = country
        self.base_url = f"https://www.vinted.{country}"
        self.api_url = f"{self.base_url}/api/v2"
        self.session = None
        self.rate_limit_delay = 1.0  # Délai de base entre les requêtes
        self.session = self._create_session()
    
    def _create_session(self) -> cloudscraper.CloudScraper:
        """Crée une session cloudscraper avec les headers appropriés."""
        scraper = cloudscraper.create_scraper(
            browser={
                'browser': 'firefox',
                'platform': 'windows',
                'desktop': True
            },
            delay=self.rate_limit_delay
        )
        
        scraper.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'fr-FR,fr;q=0.9',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Referer': f'{self.base_url}/',
            'Origin': self.base_url,
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-origin',
        })
        
        logger.info(f"Session créée pour {self.country}")
        return scraper
    
    def _handle_rate_limit(self, response) -> bool:
        """
        Gère les rate limits.
        
        Returns:
            True si on doit réessayer
        """
        if response.status_code == 429:
            retry_after = int(response.headers.get('Retry-After', 60))
            logger.warning(f"Rate limit atteint. Attente de {retry_after}s...")
            
            for i in range(retry_after, 0, -1):
                print(f"  ⏳ {i}s...", end='\r')
                time.sleep(1)
            print()
            return True
        
        return False
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Récupère les infos d'un utilisateur par ID.
        
        Args:
            user_id: ID de l'utilisateur Vinted
            
        Returns:
            Dict avec les données utilisateur ou None
        """
        url = f"{self.api_url}/users/{user_id}"
        
        try:
            response = self.session.get(url, timeout=15)
            
            # Log la réponse pour debug
            logger.debug(f"Status code: {response.status_code}")
            
            if self._handle_rate_limit(response):
                return self.get_user_by_id(user_id)  # Réessai
            
            if response.status_code == 200:
                data = response.json()
                user = data.get('user', {})
                logger.info(f"✓ Utilisateur chargé: {user.get('login', 'N/A')}")
                return user
            
            elif response.status_code == 404:
                logger.error(f"Utilisateur {user_id} non trouvé (404)")
                return None
            
            elif response.status_code == 401:
                logger.error(f"Authentification échouée (401) - Cloudflare bloque?")
                logger.debug(f"Response text (first 200 chars): {response.text[:200]}")
                return None
            
            else:
                logger.error(f"Erreur {response.status_code}: {response.text[:200]}")
                return None
        
        except Exception as e:
            logger.error(f"Erreur requête utilisateur: {e}")
            return None
        
        finally:
            time.sleep(self.rate_limit_delay)
    
    def get_user_items(self, user_id: int, max_items: int = 50) -> List[Dict[str, Any]]:
        """
        Récupère tous les articles d'un utilisateur avec pagination.
        
        Args:
            user_id: ID de l'utilisateur
            max_items: Nombre maximum d'articles à récupérer
            
        Returns:
            Liste des articles
        """
        items = []
        page = 1
        per_page = 200  # Max que l'API accepte
        
        logger.info(f"Récupération des articles pour utilisateur {user_id}...")
        
        while len(items) < max_items:
            url = f"{self.api_url}/users/{user_id}/items"
            params = {
                'page': page,
                'per_page': per_page
            }
            
            try:
                response = self.session.get(url, params=params, timeout=15)
                
                if self._handle_rate_limit(response):
                    continue
                
                if response.status_code == 200:
                    data = response.json()
                    page_items = data.get('items', [])
                    
                    if not page_items:
                        logger.info(f"Fin de la pagination (page {page})")
                        break
                    
                    items.extend(page_items)
                    pagination = data.get('pagination', {})
                    total_pages = pagination.get('total_pages', 1)
                    
                    logger.info(f"Page {page}/{total_pages}: {len(page_items)} articles (total: {len(items)})")
                    
                    if len(items) >= max_items or page >= total_pages:
                        break
                    
                    page += 1
                
                elif response.status_code == 404:
                    logger.error("Utilisateur ou endpoint introuvable")
                    break
                
                else:
                    logger.error(f"Erreur {response.status_code}")
                    break
            
            except Exception as e:
                logger.error(f"Erreur lors de la récupération page {page}: {e}")
                break
            
            finally:
                time.sleep(self.rate_limit_delay)
        
        logger.info(f"✓ {len(items)} articles récupérés (limité à {max_items})")
        return items[:max_items]
    
    def items_to_input(self, items: List[Dict[str, Any]]) -> List[ItemInput]:
        """
        Convertit les données brutes en objets ItemInput.
        
        Args:
            items: Liste des articles bruts de l'API
            
        Returns:
            Liste d'objets ItemInput
        """
        result = []
        
        for item in items:
            try:
                # Extraire les données essentielles
                price_data = item.get('price', {})
                price = price_data.get('amount', 0)
                currency = price_data.get('currency_code', 'EUR')
                
                # Photos
                photos = item.get('photos', [])
                photo_urls = [p.get('full_size_url') for p in photos if p.get('full_size_url')]
                
                # Informations vendeur
                user = item.get('user', {})
                seller_name = user.get('login', 'Unknown')
                seller_id = user.get('id', '')
                
                # Créer ItemInput
                item_input = ItemInput(
                    url=item.get('url', ''),
                    title=item.get('title', 'N/A'),
                    description=item.get('description', ''),
                    price=float(price),
                    currency=currency,
                    seller_name=seller_name,
                    seller_id=seller_id,
                    category=item.get('catalog', {}).get('title', 'Unknown'),
                    size=item.get('size', 'N/A'),
                    brand=item.get('brand', 'N/A'),
                    condition=item.get('status', 'Unknown'),
                    color=item.get('color1', 'N/A'),
                    photos=photo_urls,
                    item_id=str(item.get('id', '')),
                    scraped_at=datetime.now().isoformat()
                )
                
                result.append(item_input)
                logger.debug(f"✓ Article converti: {item_input.title[:50]}")
            
            except Exception as e:
                logger.warning(f"Erreur conversion article: {e}")
                continue
        
        return result
    
    def scrape_seller(self, seller_id: int, max_items: int = 50) -> Dict[str, Any]:
        """
        Scrape tous les données d'un vendeur.
        
        Args:
            seller_id: ID du vendeur
            max_items: Articles à récupérer
            
        Returns:
            Dict avec user_data et items
        """
        logger.info(f"🔄 Scrape du vendeur {seller_id}...")
        
        # Récupérer infos vendeur
        user_data = self.get_user_by_id(seller_id)
        if not user_data:
            return {}
        
        # Récupérer articles
        raw_items = self.get_user_items(seller_id, max_items)
        items = self.items_to_input(raw_items)
        
        result = {
            'user': user_data,
            'items': items,
            'scraped_at': datetime.now().isoformat(),
            'country': self.country,
            'item_count': len(items)
        }
        
        logger.info(f"✓ Scrape terminé: {user_data.get('login', 'N/A')} - {len(items)} articles")
        
        return result
    
    def save_results(self, data: Dict[str, Any], output_dir: str = "output_vinted") -> str:
        """
        Sauvegarde les résultats en JSON.
        
        Args:
            data: Données à sauvegarder
            output_dir: Répertoire de sortie
            
        Returns:
            Chemin du fichier généré
        """
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        seller_login = data.get('user', {}).get('login', 'unknown')
        filename = f"scrape_{seller_login}_{timestamp}.json"
        filepath = output_path / filename
        
        # Sérialiser ItemInput objects
        serializable_data = data.copy()
        serializable_data['items'] = [
            item.model_dump() if hasattr(item, 'model_dump') else item.__dict__
            for item in data.get('items', [])
        ]
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(serializable_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"✓ Résultats sauvegardés: {filepath}")
        return str(filepath)


def scrape_seller_api_v2(seller_id: int, country: str = "fr", max_items: int = 50) -> List[ItemInput]:
    """
    Fonction de scraping simple utilisant l'API v2.
    
    Args:
        seller_id: ID Vinted du vendeur
        country: Code pays
        max_items: Nombre d'articles à récupérer
        
    Returns:
        Liste d'objets ItemInput
    """
    try:
        scraper = VintedAPIv2(country=country)
        result = scraper.scrape_seller(seller_id, max_items)
        
        # Sauvegarder les résultats
        scraper.save_results(result)
        
        return result.get('items', [])
    
    except Exception as e:
        logger.error(f"Erreur scraping API v2: {e}")
        return []


if __name__ == "__main__":
    # Test de scraping
    logger.info("=== Test Vinted API v2 ===")
    
    # Exemple: scraper un vendeur
    # seller_id = 123456  # À remplacer
    # items = scrape_seller_api_v2(seller_id, country="fr", max_items=20)
    # 
    # for item in items:
    #     print(f"✓ {item.title} - {item.price}{item.currency}")
