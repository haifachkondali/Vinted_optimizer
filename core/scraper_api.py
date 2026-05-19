"""
Scraper Vinted via API v2 interne — curl_cffi pour bypass Datadome.

Requis : pip install curl-cffi

Fonctionne avec une IP résidentielle normale (ta connexion WiFi).
NE fonctionne PAS depuis un serveur/datacenter ou certains VPN.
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
    if raw is None:
        return None
    if isinstance(raw, dict):
        # Vinted renvoie parfois {"amount": "12.00", "currency_code": "EUR"}
        raw = raw.get("amount", raw)
    try:
        return float(str(raw).replace(",", ".").strip())
    except (ValueError, TypeError):
        return None


def _item_from_dict(it: dict) -> ItemInput:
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
    Affiche des logs détaillés pour diagnostiquer les mauvaises résolutions.
    """
    username_lower = username.lower()

    # ── Étape 1 : endpoint direct /api/v2/users/{login} ────────────
    try:
        r = session.get(f"{base}/api/v2/users/{username}", timeout=20)
        print(f"[DEBUG] /api/v2/users/{username} → HTTP {r.status_code}")

        if r.status_code == 200:
            data  = r.json()
            user  = data.get("user") or data
            uid   = user.get("id")
            login = user.get("login", "")
            print(f"[DEBUG] Réponse directe : login='{login}', id={uid}")

            if uid and login.lower() == username_lower:
                print(f"[OK] Profil trouvé (endpoint direct) : {login} (id={uid})")
                return uid
            else:
                print(f"[WARN] Endpoint direct : login '{login}' ≠ '{username}' — on ne l'utilise pas.")
    except Exception as e:
        print(f"[DEBUG] Endpoint direct échoué : {e}")

    # ── Étape 2 : recherche texte avec correspondance STRICTE ────
    try:
        r = session.get(
            f"{base}/api/v2/users",
            params={"search_text": username},
            timeout=20,
        )
        print(f"[DEBUG] /api/v2/users?search_text={username} → HTTP {r.status_code}")

        if r.status_code != 200:
            print(f"[ERROR] HTTP {r.status_code} — Datadome actif ou IP bloquée.")
            return None

        users = r.json().get("users", [])
        print(f"[DEBUG] {len(users)} résultat(s) : {[u.get('login') for u in users[:5]]}")

        match = next(
            (u for u in users if u.get("login", "").lower() == username_lower),
            None,
        )

        if not match:
            print(f"[ERROR] Aucune correspondance exacte pour '{username}'.")
            found = [u.get("login", "?") for u in users[:5]]
            if found:
                print(f"  Comptes similaires : {', '.join(found)}")
            return None

        uid   = match["id"]
        login = match.get("login", username)
        print(f"[OK] Profil trouvé (recherche) : {login} (id={uid})")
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
    Scrape les annonces d'un vendeur via /api/v2/users/{id}/items
    — seul endpoint qui retourne UNIQUEMENT les articles de ce vendeur.
    """
    if not CURL_CFFI_AVAILABLE:
        print("[ERROR] curl_cffi non installé. Lance : pip install curl-cffi")
        return []

    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    print(f"[INFO] Scraping vendeur '{username}' sur {base}")

    session = _make_session(country)

    user_id = _resolve_user_id(session, base, username)
    if user_id is None:
        return []

    print(f"[INFO] URL profil : {base}/member/{username} — user_id={user_id}")
    time.sleep(random.uniform(delay, delay + 1.5))

    results: List[ItemInput] = []
    page     = 1
    per_page = 20  # Vinted accepte max 20 par page sur cet endpoint

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/users/{user_id}/items",
                params={
                    "page":     page,
                    "per_page": per_page,
                },
                timeout=20,
            )

            if r.status_code == 404:
                # Endpoint items non accessible → fallback catalog avec seller_id strict
                print(f"[WARN] /users/{user_id}/items retourne 404 — fallback catalog/items?seller_id")
                return _scrape_user_via_catalog(session, base, user_id, username, max_items, delay)

            if r.status_code != 200:
                print(f"[WARN] Page {page} → HTTP {r.status_code}, arrêt.")
                break

            data      = r.json()
            # L'endpoint peut retourner {"items": [...]} ou {"data": [...]}
            raw_items = data.get("items") or data.get("data") or []

            if not raw_items:
                print(f"[INFO] Page {page} vide — fin de la pagination.")
                break

            for it in raw_items:
                results.append(_item_from_dict(it))

            total_photos = sum(len(i.images) for i in results)
            print(f"[INFO] Page {page} : {len(raw_items)} articles — {len(results)} total ({total_photos} photos)")

            # Pagination : s'arrête si moins d'une page pleine
            if len(raw_items) < per_page:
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


def _scrape_user_via_catalog(
    session,
    base: str,
    user_id: int,
    username: str,
    max_items: int,
    delay: float,
) -> List[ItemInput]:
    """
    Fallback : utilise /catalog/items avec seller_id (différent de user_id).
    Filtre STRICTEMENT les items dont seller.id == user_id.
    """
    print(f"[INFO] Fallback catalog — filtrage strict seller_id={user_id}")
    results: List[ItemInput] = []
    page     = 1
    per_page = 96

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={
                    "seller_id": user_id,
                    "page":      page,
                    "per_page":  per_page,
                    "order":     "newest_first",
                },
                timeout=20,
            )

            if r.status_code != 200:
                print(f"[WARN] Catalog fallback page {page} → HTTP {r.status_code}, arrêt.")
                break

            data      = r.json()
            raw_items = data.get("items", [])

            if not raw_items:
                break

            # Filtrage strict : garde uniquement les articles du bon vendeur
            for it in raw_items:
                seller = it.get("user") or it.get("seller") or {}
                seller_id = seller.get("id")
                if seller_id is None or seller_id == user_id:
                    results.append(_item_from_dict(it))

            total_photos = sum(len(i.images) for i in results)
            print(f"[INFO] Page {page} : {len(raw_items)} bruts → {len(results)} filtrés ({total_photos} photos)")

            pagination = data.get("pagination", {})
            if page >= pagination.get("total_pages", 1):
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 2.0))

        except Exception as e:
            print(f"[ERROR] Fallback page {page} : {e}")
            break

    final        = results[:max_items]
    total_photos = sum(len(i.images) for i in final)
    print(f"[OK] {len(final)} article(s) filtrés — {total_photos} photos au total.")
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
