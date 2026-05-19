"""
Scraper Vinted via API v2 interne — curl_cffi pour bypass Datadome.
Requis : pip install curl-cffi

Référence : https://github.com/herissondev/vinted-api-wrapper
Le paramètre correct est seller_id (et non user_id) dans /api/v2/catalog/items.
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
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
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
    session.headers["Host"]    = base.replace("https://", "")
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
        url = ph.get("full_size_url") or ph.get("url") or ph.get("src")
        if url:
            photos.append(url)
    if not photos:
        ph = item_dict.get("photo") or {}
        url = ph.get("full_size_url") or ph.get("url") or ph.get("src")
        if url:
            photos.append(url)
    return photos


def _parse_price(raw) -> Optional[float]:
    if raw is None:
        return None
    if isinstance(raw, dict):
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
    username_lower = username.lower()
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
                print(f"[OK] Profil trouvé : {login} (id={uid})")
                return uid
    except Exception as e:
        print(f"[DEBUG] Endpoint direct échoué : {e}")

    try:
        r = session.get(f"{base}/api/v2/users", params={"search_text": username}, timeout=20)
        if r.status_code != 200:
            return None
        users = r.json().get("users", [])
        match = next((u for u in users if u.get("login", "").lower() == username_lower), None)
        if not match:
            return None
        uid = match["id"]
        print(f"[OK] Profil trouvé (recherche) : {match.get('login')} (id={uid})")
        return uid
    except Exception as e:
        print(f"[ERROR] _resolve_user_id : {e}")
        return None


def scrape_user_items_api(
    username: str,
    country: str = "fr",
    max_items: int = 50,
    delay: float = 2.0,
) -> List[ItemInput]:
    """
    Scrape les annonces d'un vendeur Vinted.
    Stratégie (3 niveaux) :
      1. /api/v2/users/{id}/items
      2. /api/v2/catalog/items?seller_id={id}   ← paramètre correct
      3. /api/v2/catalog/items  + filtre user.id côté client (fallback)
    """
    if not CURL_CFFI_AVAILABLE:
        print("[ERROR] curl_cffi non installé. Lance : pip install curl-cffi")
        return []

    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    print(f"[INFO] Mode scraping vendeur : {username} ({country})")
    print(f"[INFO] Scraping vendeur '{username}' sur {base}")
    session = _make_session(country)

    user_id = _resolve_user_id(session, base, username)
    if user_id is None:
        print("[ERROR] Impossible de résoudre l'user_id.")
        return []

    print(f"[INFO] URL profil : {base}/member/{username} — user_id={user_id}")
    time.sleep(random.uniform(delay, delay + 1.5))

    # ── Stratégie 1 : endpoint dédié vendeur ───────────────────────
    results = _try_user_items_endpoint(session, base, user_id, max_items, delay)
    if results is not None:
        return results

    # ── Stratégie 2 : catalog/items?seller_id= (param correct) ───────
    print(f"[INFO] Tentative catalog/items?seller_id={user_id}...")
    results = _scrape_catalog_seller_id(session, base, user_id, max_items, delay)
    if results:
        return results

    # ── Stratégie 3 : catalog général + filtre côté client ──────────
    print(f"[INFO] Fallback : filtrage catalog côté client (user.id == {user_id})...")
    return _scrape_catalog_filter_client(session, base, user_id, max_items, delay)


def _try_user_items_endpoint(
    session, base: str, user_id: int, max_items: int, delay: float
) -> Optional[List[ItemInput]]:
    """Retourne la liste si l'endpoint fonctionne, None si 404/403."""
    results: List[ItemInput] = []
    page = 1
    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/users/{user_id}/items",
                params={"page": page, "per_page": 20},
                timeout=20,
            )
            if r.status_code in (404, 403):
                print(f"[WARN] /users/{user_id}/items retourne {r.status_code} — fallback catalog/items?seller_id")
                return None
            if r.status_code != 200:
                print(f"[WARN] Page {page} → HTTP {r.status_code}, arrêt.")
                break
            data = r.json()
            raw_items = data.get("items") or data.get("data") or []
            if not raw_items:
                break
            for it in raw_items:
                results.append(_item_from_dict(it))
            total_photos = sum(len(i.images) for i in results)
            print(f"[INFO] Page {page} : {len(raw_items)} articles — {len(results)} total ({total_photos} photos)")
            if len(raw_items) < 20:
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 2.0))
        except Exception as e:
            print(f"[ERROR] Page {page} : {e}")
            break

    final = results[:max_items]
    if final:
        print(f"[OK] {len(final)} article(s) récupérés (endpoint direct).")
    return final if final else None


def _scrape_catalog_seller_id(
    session, base: str, user_id: int, max_items: int, delay: float
) -> List[ItemInput]:
    """
    Utilise le paramètre seller_id (et non user_id) dans /api/v2/catalog/items.
    C'est le paramètre utilisé par Vinted dans les URLs de profil vendeur.
    """
    results: List[ItemInput] = []
    page = 1

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={
                    "seller_id": user_id,
                    "page":      page,
                    "per_page":  20,
                    "order":     "newest_first",
                },
                timeout=20,
            )
            if r.status_code != 200:
                print(f"[WARN] catalog?seller_id → HTTP {r.status_code}")
                break

            data = r.json()
            raw_items = data.get("items", [])
            if not raw_items:
                break

            for it in raw_items:
                results.append(_item_from_dict(it))

            total_photos = sum(len(i.images) for i in results)
            print(f"[INFO] Page {page} : {len(raw_items)} bruts → {len(results)} filtrés ({total_photos} photos)")

            pagination = data.get("pagination", {})
            total_pages = pagination.get("total_pages", 1)
            if page >= total_pages or len(raw_items) < 20:
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 1.5))

        except Exception as e:
            print(f"[ERROR] Page {page} : {e}")
            break

    final = results[:max_items]
    if final:
        print(f"[OK] {len(final)} article(s) récupérés via seller_id — {sum(len(i.images) for i in final)} photos au total.")
    return final


def _scrape_catalog_filter_client(
    session, base: str, user_id: int, max_items: int, delay: float
) -> List[ItemInput]:
    """
    Dernier recours : catalogue général filtré côté client sur user.id.
    S'arrête après MAX_PAGES_SANS_MATCH pages consécutives sans résultat.
    """
    results: List[ItemInput] = []
    page = 1
    pages_sans_match = 0
    MAX_PAGES_SANS_MATCH = 10

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={"page": page, "per_page": 96, "order": "newest_first"},
                timeout=20,
            )
            if r.status_code != 200:
                print(f"[WARN] HTTP {r.status_code}, arrêt.")
                break

            data = r.json()
            raw_items = data.get("items", [])
            if not raw_items:
                break

            avant = len(results)
            for it in raw_items:
                if (it.get("user") or {}).get("id") == user_id:
                    results.append(_item_from_dict(it))
            nouveaux = len(results) - avant

            pages_sans_match = 0 if nouveaux > 0 else pages_sans_match + 1
            total_photos = sum(len(i.images) for i in results)
            print(f"[INFO] Page {page} : {len(raw_items)} bruts → +{nouveaux} ({len(results)} filtrés, {total_photos} photos)")

            if pages_sans_match >= MAX_PAGES_SANS_MATCH:
                print(f"[INFO] {MAX_PAGES_SANS_MATCH} pages sans article de toi — fin.")
                break

            pagination = data.get("pagination", {})
            if page >= pagination.get("total_pages", 1):
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 1.5))

        except Exception as e:
            print(f"[ERROR] Page {page} : {e}")
            break

    final = results[:max_items]
    print(f"[OK] {len(final)} article(s) de l'utilisateur {user_id} — {sum(len(i.images) for i in final)} photos au total.")
    return final


def scrape_catalog_api(
    search_text: str,
    country: str = "fr",
    max_items: int = 50,
    delay: float = 2.0,
) -> List[ItemInput]:
    """Scrape le catalogue Vinted par recherche texte."""
    if not CURL_CFFI_AVAILABLE:
        print("[ERROR] curl_cffi non installé. Lance : pip install curl-cffi")
        return []

    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    print(f"[INFO] Recherche catalogue '{search_text}' sur {base}")
    session = _make_session(country)
    results: List[ItemInput] = []
    page = 1

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={"search_text": search_text, "page": page, "per_page": min(max_items, 96), "order": "newest_first"},
                timeout=20,
            )
            if r.status_code != 200:
                break
            data = r.json()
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

    final = results[:max_items]
    print(f"[OK] {len(final)} résultat(s) — {sum(len(i.images) for i in final)} photos au total.")
    return final
