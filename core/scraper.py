from __future__ import annotations
import sys
import time
import socket
from typing import List
from .models import ItemInput

try:
    from vinted_scraper import VintedScraper
except ImportError:
    VintedScraper = None


# ─── Configuration réseau globale ────────────────────────────
socket.setdefaulttimeout(30)  # Timeout global 30 secondes


def _debug_item_structure(item, max_attrs: int = 5) -> None:
    """Helper to debug item structure and find photo attributes."""
    print("  [DEBUG] Structure de l'article :")
    attrs = [a for a in dir(item) if not a.startswith('_')]
    for attr in attrs[:max_attrs]:
        val = getattr(item, attr, None)
        val_type = type(val).__name__
        # Afficher les premiers 100 chars de la valeur
        val_str = str(val)[:100] if val else "None"
        print(f"    - {attr}: {val_type} = {val_str}")
    if len(attrs) > max_attrs:
        print(f"    ... et {len(attrs) - max_attrs} autres attributs")


def scrape_user_items(username: str, country: str = "fr", max_items: int = 50, delay: float = 1.0, debug: bool = False) -> List[ItemInput]:
    """Scrape items from a Vinted user profile.
    
    Args:
        username: Vinted user username
        country: Country code (fr/be/es/de/it)
        max_items: Maximum number of items to scrape
        delay: Delay between requests in seconds
        debug: Enable debug output for photo extraction

        
    Returns:
        List of ItemInput objects
    """
    if VintedScraper is None:
        print("[ERROR] vinted_scraper non installe. Lance : pip install vinted_scraper==2.4.0")
        sys.exit(1)

    print(f"[INFO] Scraping Vinted - vendeur : {username}")
    print(f"[INFO] Pays : {country}, délai : {delay}s, timeout : 30s")
    
    try:
        scraper = VintedScraper(f"https://www.vinted.{country}")
    except Exception as e:
        print(f"[ERROR] Erreur initialisation scraper : {e}")
        return []

    params = {
        "search_text": username,
        "per_page": min(max_items, 96),
        "order": "newest_first",
    }

    print("[INFO] Recherche d'articles... (cela peut prendre du temps)", end="", flush=True)
    try:
        raw_items = scraper.search(params)
        print(" ✓")
    except socket.timeout:
        print(" ✗")
        print("[ERROR] Timeout réseau (30s) - Vinted ne répond pas")
        print("  💡 Solutions :")
        print("     1. Vérifier ta connexion Internet")
        print("     2. Augmenter le délai : --delay 5.0")
        print("     3. Vinted peut bloquer les scrapers automatiques")
        print("     4. Essayer via un VPN ou proxy")
        return []
    except ConnectionError as e:
        print(" ✗")
        print(f"[ERROR] Erreur connexion : {e}")
        print("  Vérifie ta connexion ou si Vinted est accessible")
        return []
    except Exception as exc:
        print(" ✗")
        print(f"[ERROR] Erreur scraping : {exc}")
        print("   Augmente --delay ou verifie ta connexion.")
        return []

    if not raw_items:
        print("   ⚠️  Aucun article trouvé pour ce pseudo.")
        return []

    print(f"[OK] {len(raw_items)} article(s) trouvé(s), traitement en cours...")

    results: List[ItemInput] = []
    for it in raw_items[:max_items]:
        try:
            price = None
            raw_price = getattr(it, "price", None)
            if raw_price is not None:
                try: price = float(str(raw_price).replace(",", "."))
                except ValueError: pass

            # ─── Extraction photos avec fallbacks multiples ─────
            photos = []
            photo_sources = [
                getattr(it, "photos", None),
                getattr(it, "photo", None),
                getattr(it, "images", None),
                getattr(it, "picture", None),
            ]
            
            for photo_list in photo_sources:
                if not photo_list:
                    continue
                # Gérer les listes/itérables
                if isinstance(photo_list, (list, tuple)):
                    for ph in photo_list:
                        if isinstance(ph, dict):
                            # Si c'est un dict, chercher les clés URL courantes
                            u = ph.get("full_size_url") or ph.get("url") or ph.get("src")
                        else:
                            # Si c'est un objet, chercher les attributs
                            u = getattr(ph, "full_size_url", None) or getattr(ph, "url", None) or getattr(ph, "src", None)
                        if u:
                            photos.append(u)
                # Gérer le cas où c'est directement un dict ou objet unique
                elif isinstance(photo_list, dict):
                    u = photo_list.get("full_size_url") or photo_list.get("url") or photo_list.get("src")
                    if u:
                        photos.append(u)
                else:
                    u = getattr(photo_list, "full_size_url", None) or getattr(photo_list, "url", None) or getattr(photo_list, "src", None)
                    if u:
                        photos.append(u)
                
                # Si on a trouvé des photos, arrêter la recherche
                if photos:
                    break
            
            # Debug : afficher le nombre de photos trouvées
            if not photos:
                title = getattr(it, "title", "unknown")
                print(f"  [DEBUG] Aucune photo trouvée pour : {title}")
                if debug:
                    _debug_item_structure(it)

            m = getattr(it, "brand_title", None) or getattr(it, "brand", None)
            s = getattr(it, "status", None)

            results.append(ItemInput(
                titre       = getattr(it, "title", "") or "",
                description = getattr(it, "description", "") or "",
                prix_actuel = price,
                marque      = str(m) if m else None,
                etat        = str(s) if s else None,
                vues        = getattr(it, "view_count", None),
                favoris     = getattr(it, "favourite_count", None),
                images      = photos,
                url         = getattr(it, "url", None),
            ))
        except Exception as e:
            print(f"  [WARN] Article ignore : {e}")
        time.sleep(delay)

    print(f"[OK] {len(results)} article(s) analysé(s) avec succès !")
    return results