"""
Scraper Vinted alternatif utilisant cloudscraper pour contourner Cloudflare.
Basé sur https://github.com/Gertje823/Vinted-Scraper

Cette approche utilise l'API Vinted directement avec protection contre Cloudflare.
"""

from __future__ import annotations
import sys
import time
from typing import List
from .models import ItemInput

try:
    import cloudscraper
except ImportError:
    cloudscraper = None


def create_vinted_session(country: str = "fr") -> object | None:
    """
    Crée une session Vinted avec cloudscraper pour contourner Cloudflare.
    
    Args:
        country: Code pays (fr, be, es, de, it, etc.)
        
    Returns:
        Session cloudscraper ou None si erreur
    """
    if cloudscraper is None:
        print("[ERROR] cloudscraper non installé. Lance : pip install cloudscraper>=1.2.71")
        return None
    
    try:
        scraper = cloudscraper.create_scraper()
        scraper.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'fr-FR,fr;q=0.9',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Referer': f'https://www.vinted.{country}/',
        }
        
        # Test la connexion
        test_url = f"https://www.vinted.{country}/api/v2/users"
        response = scraper.get(test_url, timeout=10)
        
        if response.status_code == 200:
            print(f"[OK] Session Vinted créée pour {country}")
            return scraper
        else:
            print(f"[WARN] Code {response.status_code} lors du test")
            return scraper  # Retourner quand même pour essayer
            
    except Exception as e:
        print(f"[ERROR] Erreur création session : {e}")
        return None


def scrape_user_items_cloudscraper(
    username: str, 
    country: str = "fr", 
    max_items: int = 50, 
    delay: float = 1.5
) -> List[ItemInput]:
    """
    Scrape les articles d'un utilisateur Vinted via l'API directe avec cloudscraper.
    
    Args:
        username: Pseudo Vinted (username ou user_id)
        country: Code pays
        max_items: Nombre max d'articles
        delay: Délai entre requêtes
        
    Returns:
        Liste d'ItemInput
    """
    
    session = create_vinted_session(country)
    if session is None:
        print("[ERROR] Impossible de créer une session Vinted")
        return []
    
    print(f"[INFO] Recherche de l'utilisateur : {username}")
    
    # Essayer plusieurs approches pour trouver l'utilisateur
    user_id = None
    
    # Approche 1 : username est un ID numérique
    if username.isdigit():
        user_id = username
    
    # Approche 2 : Chercher via la page de profil public
    if user_id is None:
        try:
            profile_url = f"https://www.vinted.{country}/{username}"
            response = session.get(profile_url, timeout=15, allow_redirects=True)
            
            # Chercher l'ID utilisateur dans le HTML
            import re
            match = re.search(r'"userId":(\d+)', response.text)
            if match:
                user_id = match.group(1)
                print(f"[OK] Utilisateur trouvé - ID: {user_id}")
            
        except Exception as e:
            print(f"[WARN] Erreur approche 1 : {e}")
    
    # Approche 3 : Chercher via l'API de recherche
    if user_id is None:
        try:
            # Chercher dans les membres
            search_url = f"https://www.vinted.{country}/api/v2/users?search_text={username}"
            response = session.get(search_url, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if 'users' in data and len(data['users']) > 0:
                    user_id = data['users'][0]['id']
                    print(f"[OK] Utilisateur trouvé - ID: {user_id}")
            
        except Exception as e:
            print(f"[WARN] Erreur approche 2 : {e}")
    
    if user_id is None:
        print(f"[ERROR] Impossible de trouver l'utilisateur '{username}'")
        print("  💡 Vérifie que le pseudo existe et que le compte est public")
        return []
    
    # ── Récupérer tous les articles de cet utilisateur ──────
    print(f"[INFO] Récupération des articles... ", end="", flush=True)
    
    all_items = []
    page = 1
    
    try:
        while len(all_items) < max_items:
            items_url = f"https://www.vinted.{country}/api/v2/users/{user_id}/items?page={page}&per_page=100"
            response = session.get(items_url, timeout=15)
            
            if response.status_code == 404:
                print(f"✗ (utilisateur n'existe pas ou profil privé)")
                return []
            elif response.status_code == 429:
                print(f"⚠️ (ratelimit, attente 30s)")
                time.sleep(30)
                continue
            elif response.status_code != 200:
                print(f"✗ (code {response.status_code})")
                if response.status_code == 401:
                    print("  [HINT] API non authentifiée. Vinted peut bloquer les accès")
                return []
            
            data = response.json()
            
            if 'items' not in data or len(data['items']) == 0:
                break
            
            all_items.extend(data['items'])
            
            # Vérifier s'il y a d'autres pages
            pagination = data.get('pagination', {})
            if page >= pagination.get('total_pages', 1):
                break
            
            page += 1
            time.sleep(delay)
        
        print(f"✓ ({len(all_items)} articles trouvés)")
        
    except Exception as e:
        print(f"✗ (erreur : {e})")
        return []
    
    # ── Convertir les articles en ItemInput ────────────────
    results: List[ItemInput] = []
    
    for item in all_items[:max_items]:
        try:
            # Extraire les données
            price = None
            if 'price' in item and item['price']:
                try:
                    price_data = item['price']
                    if isinstance(price_data, dict):
                        price = float(str(price_data.get('amount', 0)))
                    else:
                        price = float(str(price_data).replace(",", "."))
                except (ValueError, TypeError):
                    pass
            
            # Extraire les images
            photos = []
            if 'photos' in item and item['photos']:
                for photo in item['photos']:
                    if isinstance(photo, dict):
                        # Essayer plusieurs clés possibles
                        url = (photo.get('full_size_url') or 
                               photo.get('url') or 
                               photo.get('high_resolution', {}).get('url'))
                        if url:
                            photos.append(url)
            
            # Créer l'objet ItemInput
            results.append(ItemInput(
                titre=item.get('title', ''),
                description=item.get('description', ''),
                prix_actuel=price,
                marque=item.get('brand', None),
                etat=item.get('status', None),
                categorie=item.get('catalog', {}).get('title') if isinstance(item.get('catalog'), dict) else item.get('catalog'),
                vues=item.get('view_count', None),
                favoris=item.get('favourite_count', None),
                images=photos,
                url=item.get('url', None),
            ))
            
            print(f"  [OK] {item.get('title', 'Sans titre')[:50]}... ({len(photos)} photos)")
            
        except Exception as e:
            print(f"  [WARN] Article ignoré : {e}")
            continue
    
    print(f"[OK] {len(results)} article(s) analysé(s) avec succès !")
    return results
