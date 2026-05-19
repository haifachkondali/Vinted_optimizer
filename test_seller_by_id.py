#!/usr/bin/env python
"""Fonction pour scraper par seller_id"""

from typing import List
from core.models import ItemInput
import sys

def scrape_seller_by_id(seller_id: int, country: str = "fr", max_items: int = 50) -> List[ItemInput]:
    """
    Scrape les articles d'un vendeur par son ID.
    
    Args:
        seller_id: ID du vendeur Vinted
        country: Code du pays (fr, be, etc.)
        max_items: Nombre d'articles max
        
    Returns:
        Liste d'objets ItemInput
    """
    try:
        from vinted_scraper import VintedScraper
    except ImportError:
        print("[ERROR] vinted_scraper non installé")
        sys.exit(1)
    
    print(f"[INFO] Scraping vendeur {seller_id} ({country})...")
    
    try:
        scraper = VintedScraper(f"https://www.vinted.{country}")
    except Exception as e:
        print(f"[ERROR] Erreur init scraper: {e}")
        return []
    
    # Utiliser owner_id comme paramètre de recherche
    params = {
        "owner_id": seller_id,
        "per_page": min(max_items, 96),
        "order": "newest_first",
    }
    
    print("[INFO] Recherche d'articles...", end="", flush=True)
    try:
        raw_items = scraper.search(params)
        print(f" ✓ ({len(raw_items)} trouvés)")
    except Exception as e:
        print(f" ✗")
        print(f"[ERROR] {e}")
        return []
    
    if not raw_items:
        print("[WARN] Aucun article trouvé")
        return []
    
    results: List[ItemInput] = []
    for item in raw_items[:max_items]:
        try:
            price = None
            raw_price = getattr(item, "price", None)
            if raw_price:
                try:
                    price = float(str(raw_price).replace(",", "."))
                except ValueError:
                    pass
            
            photos = []
            photo_sources = [
                getattr(item, "photos", None),
                getattr(item, "photo", None),
                getattr(item, "images", None),
                getattr(item, "picture", None),
            ]
            
            for photo_list in photo_sources:
                if not photo_list:
                    continue
                if isinstance(photo_list, (list, tuple)):
                    for ph in photo_list:
                        if isinstance(ph, dict):
                            u = ph.get("full_size_url") or ph.get("url") or ph.get("src")
                        else:
                            u = getattr(ph, "full_size_url", None) or getattr(ph, "url", None) or getattr(ph, "src", None)
                        if u:
                            photos.append(u)
                elif isinstance(photo_list, dict):
                    u = photo_list.get("full_size_url") or photo_list.get("url") or photo_list.get("src")
                    if u:
                        photos.append(u)
                else:
                    u = getattr(photo_list, "full_size_url", None) or getattr(photo_list, "url", None) or getattr(photo_list, "src", None)
                    if u:
                        photos.append(u)
                
                if photos:
                    break
            
            title = getattr(item, "title", "unknown")
            brand = getattr(item, "brand_title", None) or getattr(item, "brand", None)
            status = getattr(item, "status", None)
            size = getattr(item, "size_title", None) or getattr(item, "size", None)
            
            result = ItemInput(
                title=title or "unknown",
                price=price,
                currency="EUR",
                brand=brand or "unknown",
                size=size,
                photos=photos,
                status=status,
            )
            results.append(result)
            
        except Exception as e:
            print(f"   [WARN] Erreur processing item: {e}")
            continue
    
    print(f"[OK] {len(results)} articles traités")
    return results


if __name__ == "__main__":
    seller_id = 161248650
    items = scrape_seller_by_id(seller_id, max_items=10)
    
    print(f"\n✅ {len(items)} articles trouvés:")
    for i, item in enumerate(items[:5], 1):
        print(f"  {i}. {item.title[:50]}")
        print(f"     Prix: {item.price} {item.currency}")
