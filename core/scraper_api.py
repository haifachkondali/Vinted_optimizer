"""
Scraper Vinted via API v2 interne — curl_cffi pour bypass Datadome.

Requis : pip install curl-cffi

Fonctionne avec une IP résidentielle normale (ta connexion WiFi).
NE fonctionne PAS depuis un serveur/datacenter ou certains VPN.

Usage :
    from core.scraper_api import scrape_user_items_api, scrape_catalog_api

    # Récupérer les articles d'un vendeur (avec photos)
    items = scrape_user_items_api("pseudo_vendeur", country="fr", max_items=50)

    # Rechercher dans le catalogue
    items = scrape_catalog_api("nike air max", country="fr", max_items=30)
"""
from __future__ import annotations
import time
import random
from typing import List, Optional
from .models import ItemInput

try:
    from curl_cffi import requests as cffi_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False


VINTED_DOMAINS = {
    "fr": "https://www.vinted.fr",
    "be": "https://www.vinted.be",
    "es": "https://www.vinted.es",
    "de": "https://www.vinted.de",
    "it": "https://www.vinted.it",
    "nl": "https://www.vinted.nl",
    "pl": "https://www.vinted.pl",
}

_BASE_HEADERS = {
    "Accept":          "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "DNT":             "1",
    "Connection":      "keep-alive",
    "Sec-Fetch-Dest":  "empty",
    "Sec-Fetch-Mode":  "cors",
    "Sec-Fetch-Site":  "same-origin",
}


def _make_session(country: str = "fr") -> "cffi_requests.Session":
    """
    Crée une session curl_cffi avec fingerprint TLS Chrome 131.
    Effectue un warm-up sur la page d'accueil pour obtenir les cookies Datadome.
    """
    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    session = cffi_requests.Session(impersonate="chrome131")
    session.headers.update(_BASE_HEADERS)
    session.headers["Referer"] = f"{base}/"
    session.headers["Origin"]  = base

    print("[INFO] Warm-up session (obtention cookies Datadome)...", end="", flush=True)
    try:
        session.get(base, timeout=15)
        print(" ✓")
        time.sleep(random.uniform(1.5, 3.0))
    except Exception as e:
        print(f" ⚠ ({e})")
    return session


def _extract_photos(item_dict: dict) -> List[str]:
    """Extrait toutes les URLs de photos complètes d'un item JSON Vinted."""
    photos: List[str] = []
    for ph in item_dict.get("photos", []):
        url = (
            ph.get("full_size_url")
            or ph.get("url")
            or ph.get("src")
        )
        if url:
            photos.append(url)
    return photos


def _parse_price(raw) -> Optional[float]:
    """Convertit n'importe quel format de prix en float."""
    if raw is None:
        return None
    try:
        return float(str(raw).replace(",", ".").strip())
    except (ValueError, TypeError):
        return None


def _item_from_dict(it: dict) -> ItemInput:
    """Convertit un dict JSON Vinted en ItemInput."""
    return ItemInput(
        titre       = it.get("title", "") or "",
        description = it.get("description", "") or "",
        prix_actuel = _parse_price(it.get("price")),
        marque      = it.get("brand_title") or it.get("brand") or None,
        etat        = it.get("status") or None,
        categorie   = it.get("category_title") or None,
        vues        = it.get("view_count"),
        favoris     = it.get("favourite_count"),
        images      = _extract_photos(it),
        url         = it.get("url"),
    )


def _resolve_user_id(session, base: str, username: str) -> Optional[int]:
    """
    Résout un pseudo Vinted en user_id.

    Stratégie en 2 étapes :
      1. Essaie /api/v2/users/{login} (endpoint direct, plus fiable)
      2. Fallback sur /api/v2/users?search_text= avec correspondance EXACTE obligatoire
         → JAMAIS de fallback sur users[0] pour éviter de scraper le mauvais compte.
    """
    # ── Étape 1 : endpoint direct par login ──────────────────────
    try:
        r = session.get(
            f"{base}/api/v2/users/{username}",
            timeout=20,
        )
        if r.status_code == 200:
            data  = r.json()
            user  = data.get("user") or data  # selon la structure retournée
            uid   = user.get("id")
            login = user.get("login", username)
            if uid and login.lower() == username.lower():
                print(f"[OK] Profil trouvé : {login} (id={uid})")
                return uid
    except Exception:
        pass  # on tente le fallback

    # ── Étape 2 : recherche texte avec correspondance exacte ─────
    try:
        r = session.get(
            f"{base}/api/v2/users",
            params={"search_text": username},
            timeout=20,
        )
        if r.status_code != 200:
            print(f"[ERROR] Réponse HTTP {r.status_code} lors de la recherche du profil.")
            print("  💡 Essaie depuis ta connexion WiFi perso (pas un VPN/datacenter).")
            return None

        users = r.json().get("users", [])

        # Correspondance STRICTE uniquement — jamais de users[0] par défaut
        match = next(
            (u for u in users if u.get("login", "").lower() == username.lower()),
            None,
        )

        if not match:
            # Affiche les logins trouvés pour aider au débogage
            found_logins = [u.get("login", "?") for u in users[:5]]
            print(f"[ERROR] Aucune correspondance exacte pour '{username}'.")
            if found_logins:
                print(f"  Comptes similaires trouvés : {', '.join(found_logins)}")
                print(f"  👉 Vérifie l'orthographe exacte de ton pseudo Vinted.")
            return None

        uid   = match["id"]
        login = match.get("login", username)
        print(f"[OK] Profil trouvé : {login} (id={uid})")
        return uid

    except Exception as e:
        print(f"[ERROR] Erreur recherche profil : {e}")
        return None


def scrape_user_items_api(
    username: str,
    country: str = "fr",
    max_items: int = 50,
    delay: float = 2.0,
) -> List[ItemInput]:
    """
    Scrape les annonces d'un vendeur Vinted via l'API v2 interne.
    Utilise /catalog/items?user_id= (endpoint actif en 2026).
    /users/{id}/items est mort → 404.

    Args:
        username  : pseudo du vendeur Vinted (doit être exact)
        country   : code pays (fr/be/es/de/it/nl/pl)
        max_items : nombre max d'articles à récupérer
        delay     : délai de base entre requêtes (secondes)
    """
    if not CURL_CFFI_AVAILABLE:
        print("[ERROR] curl_cffi non installé. Lance : pip install curl-cffi")
        return []

    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    print(f"[INFO] Scraping vendeur '{username}' sur {base}")

    session = _make_session(country)

    # ── Étape 1 : résoudre le pseudo → user_id ────────────────
    user_id = _resolve_user_id(session, base, username)
    if user_id is None:
        return []

    time.sleep(random.uniform(delay, delay + 1.5))

    # ── Étape 2 : /catalog/items?user_id= (endpoint actif) ───
    # NOTE : /api/v2/users/{id}/items retourne 404 depuis 2025.
    results: List[ItemInput] = []
    page     = 1
    per_page = min(max_items, 20)

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={
                    "user_id":  user_id,
                    "page":     page,
                    "per_page": per_page,
                    "order":    "newest_first",
                },
                timeout=20,
            )

            if r.status_code != 200:
                print(f"[WARN] Page {page} → HTTP {r.status_code}, arrêt.")
                break

            data      = r.json()
            raw_items = data.get("items", [])
            if not raw_items:
                print(f"[INFO] Page {page} vide — fin de la pagination.")
                break

            for it in raw_items:
                results.append(_item_from_dict(it))

            total_photos = sum(len(i.images) for i in results)
            print(f"[INFO] Page {page} : {len(raw_items)} articles — {len(results)} total ({total_photos} photos)")

            pagination = data.get("pagination", {})
            if page >= pagination.get("total_pages", 1):
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 2.0))

        except Exception as e:
            print(f"[ERROR] Page {page} : {e}")
            break

    final        = results[:max_items]
    total_photos = sum(len(i.images) for i in final)
    print(f"[OK] {len(final)} article(s) récupéré(s) — {total_photos} photos au total.")
    return final


def scrape_catalog_api(
    search_text: str,
    country: str = "fr",
    max_items: int = 50,
    delay: float = 2.0,
) -> List[ItemInput]:
    """
    Scrape le catalogue Vinted par recherche texte.
    Utile pour analyser la concurrence sur un article donné.

    Args:
        search_text : texte de recherche (ex: "nike air max 42")
        country     : code pays
        max_items   : nombre max de résultats
        delay       : délai de base entre requêtes
    """
    if not CURL_CFFI_AVAILABLE:
        print("[ERROR] curl_cffi non installé. Lance : pip install curl-cffi")
        return []

    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    print(f"[INFO] Recherche catalogue '{search_text}' sur {base}")

    session  = _make_session(country)
    results: List[ItemInput] = []
    page     = 1
    per_page = min(max_items, 96)

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={
                    "search_text": search_text,
                    "page":        page,
                    "per_page":    per_page,
                    "order":       "newest_first",
                },
                timeout=20,
            )
            if r.status_code != 200:
                print(f"[WARN] HTTP {r.status_code} — Datadome actif, arrêt.")
                break

            data      = r.json()
            raw_items = data.get("items", [])
            if not raw_items:
                break

            for it in raw_items:
                results.append(_item_from_dict(it))

            print(f"[INFO] Page {page} : {len(raw_items)} résultats — {len(results)} total")

            pagination = data.get("pagination", {})
            if page >= pagination.get("total_pages", 1):
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 1.5))

        except Exception as e:
            print(f"[ERROR] {e}")
            break

    final        = results[:max_items]
    total_photos = sum(len(i.images) for i in final)
    print(f"[OK] {len(final)} résultat(s) — {total_photos} photos au total.")
    return final
