"""
Scraper Vinted — curl_cffi pour bypass Datadome.
Requis : pip install curl-cffi beautifulsoup4

Stratégie principale : extraire les données JSON embarquées dans le HTML
de la page profil vendeur (__NEXT_DATA__ / data-js-react-on-rails-store).
Ces données contiennent seller_id=161248650 comme observé dans le DOM.
"""
from __future__ import annotations
import time
import random
import json
import re
from typing import List, Optional
from .models import ItemInput

try:
    from curl_cffi import requests as cffi_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False

try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False

VINTED_DOMAINS = {
    "fr": "https://www.vinted.fr",
    "be": "https://www.vinted.be",
    "es": "https://www.vinted.es",
    "de": "https://www.vinted.de",
    "it": "https://www.vinted.it",
    "nl": "https://www.vinted.nl",
    "pl": "https://www.vinted.pl",
}

_HTML_HEADERS = {
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept":          "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "DNT":             "1",
    "Connection":      "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest":  "document",
    "Sec-Fetch-Mode":  "navigate",
    "Sec-Fetch-Site":  "none",
    "Sec-Fetch-User":  "?1",
}

_API_HEADERS = {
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


def _make_session(country: str = "fr", html_mode: bool = False) -> "cffi_requests.Session":
    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    session = cffi_requests.Session(impersonate="chrome131")
    headers = _HTML_HEADERS if html_mode else _API_HEADERS
    session.headers.update(headers)
    session.headers["Referer"] = f"{base}/"
    session.headers["Origin"]  = base
    print("[INFO] Warm-up session (obtention cookies Datadome)...", end="", flush=True)
    try:
        # Warm-up avec headers HTML pour obtenir les bons cookies
        tmp = cffi_requests.Session(impersonate="chrome131")
        tmp.headers.update(_HTML_HEADERS)
        tmp.get(base, timeout=15)
        # Copie les cookies
        session.cookies.update(tmp.cookies)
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
        if r.status_code == 200:
            users = r.json().get("users", [])
            match = next((u for u in users if u.get("login", "").lower() == username_lower), None)
            if match:
                uid = match["id"]
                print(f"[OK] Profil trouvé (recherche) : {match.get('login')} (id={uid})")
                return uid
    except Exception as e:
        print(f"[ERROR] _resolve_user_id : {e}")
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Stratégie 1 : scraping HTML de la page profil (__NEXT_DATA__)
# ─────────────────────────────────────────────────────────────────────────────

def _extract_items_from_html(html: str, user_id: int) -> List[dict]:
    """
    Cherche les items embarqués dans le HTML de la page profil.
    Vinted injecte les données dans plusieurs formats selon la version :
      - <script id="__NEXT_DATA__"> (Next.js)
      - <script data-js-react-on-rails-store="...">
      - Regex sur seller_id dans les blocs JSON inline
    """
    found: List[dict] = []

    # ─ Tentative 1 : __NEXT_DATA__ (Next.js) ──────────────────────
    m = re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', html, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(1))
            items = _deep_find_items(data, user_id)
            if items:
                print(f"[DEBUG] __NEXT_DATA__ : {len(items)} items trouvés")
                found.extend(items)
        except Exception as e:
            print(f"[DEBUG] __NEXT_DATA__ parse error : {e}")

    # ─ Tentative 2 : React on Rails store ────────────────────────
    if not found:
        for m in re.finditer(r'<script[^>]+data-js-react-on-rails-store[^>]*>(.*?)</script>', html, re.DOTALL):
            try:
                data = json.loads(m.group(1))
                items = _deep_find_items(data, user_id)
                if items:
                    print(f"[DEBUG] react-on-rails-store : {len(items)} items trouvés")
                    found.extend(items)
                    break
            except Exception:
                pass

    # ─ Tentative 3 : regex brute sur seller_id ──────────────────────
    if not found:
        pattern = rf'\{{[^{{}}]*"seller_id"\s*:\s*{user_id}[^{{}}]*\}}'
        for m in re.finditer(pattern, html):
            try:
                obj = json.loads(m.group(0))
                if obj.get("item_id") or obj.get("id"):
                    found.append(obj)
            except Exception:
                pass
        if found:
            print(f"[DEBUG] Regex brute : {len(found)} items trouvés")

    return found


def _deep_find_items(data, user_id: int, _depth: int = 0) -> List[dict]:
    """Cherche récursivement les listes d'items appartenant à user_id."""
    if _depth > 8:
        return []
    results = []
    if isinstance(data, dict):
        # Si c'est un item avec seller_id ou user.id
        sid = data.get("seller_id") or (data.get("user") or {}).get("id")
        if sid == user_id and (data.get("title") or data.get("item_id")):
            results.append(data)
            return results
        for v in data.values():
            results.extend(_deep_find_items(v, user_id, _depth + 1))
    elif isinstance(data, list):
        for item in data:
            results.extend(_deep_find_items(item, user_id, _depth + 1))
    return results


def _scrape_profile_html(
    session, base: str, username: str, user_id: int, max_items: int, delay: float
) -> List[ItemInput]:
    """Scrape la page HTML du profil vendeur et extrait les items embarqués."""
    # Session HTML dédiée
    html_session = cffi_requests.Session(impersonate="chrome131")
    html_session.headers.update(_HTML_HEADERS)
    html_session.headers["Host"] = base.replace("https://", "")
    html_session.cookies.update(session.cookies)

    results: List[ItemInput] = []
    page = 1

    # URLs à essayer dans l'ordre
    profile_urls = [
        f"{base}/member/{username}/items",
        f"{base}/member/{user_id}/items",
        f"{base}/member/{username}",
    ]

    while len(results) < max_items:
        url_tried = False
        for profile_url in (profile_urls if page == 1 else [profile_urls[0]]):
            try:
                params = {"page": page} if page > 1 else None
                r = html_session.get(profile_url, params=params, timeout=25)
                print(f"[DEBUG] GET {profile_url}{'?page='+str(page) if page>1 else ''} → HTTP {r.status_code}")
                if r.status_code != 200:
                    continue
                url_tried = True
                items_raw = _extract_items_from_html(r.text, user_id)
                if not items_raw:
                    print(f"[DEBUG] Aucun item trouvé dans le HTML page {page}")
                    return results
                for it in items_raw:
                    results.append(_item_from_dict(it))
                print(f"[INFO] Page {page} HTML : {len(items_raw)} items — {len(results)} total")
                break
            except Exception as e:
                print(f"[DEBUG] {profile_url} : {e}")

        if not url_tried:
            break

        # Vérifie s'il y a une page suivante
        if len(results) < max_items and len(items_raw) > 0:
            page += 1
            time.sleep(random.uniform(delay, delay + 1.5))
        else:
            break

    final = results[:max_items]
    print(f"[OK] {len(final)} article(s) extraits du HTML — {sum(len(i.images) for i in final)} photos.")
    return final


# ─────────────────────────────────────────────────────────────────────────────
# Stratégie 2 : API v2 catalog/items?seller_id=
# ─────────────────────────────────────────────────────────────────────────────

def _scrape_catalog_seller_id(
    session, base: str, user_id: int, max_items: int, delay: float
) -> List[ItemInput]:
    results: List[ItemInput] = []
    page = 1
    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={"seller_id": user_id, "page": page, "per_page": 20, "order": "newest_first"},
                timeout=20,
            )
            if r.status_code != 200:
                print(f"[WARN] catalog?seller_id → HTTP {r.status_code}")
                break
            data = r.json()
            raw_items = data.get("items", [])
            # Vérifie que Vinted a bien filtré (sinon retourne items aléatoires)
            matched = [it for it in raw_items if (it.get("user") or {}).get("id") == user_id]
            if not matched and raw_items:
                print(f"[WARN] seller_id ignoré par Vinted (0/{len(raw_items)} items correspondent)")
                break
            if not matched:
                break
            for it in matched:
                results.append(_item_from_dict(it))
            total_photos = sum(len(i.images) for i in results)
            print(f"[INFO] Page {page} API : {len(matched)} items — {len(results)} total ({total_photos} photos)")
            pagination = data.get("pagination", {})
            if page >= pagination.get("total_pages", 1) or len(matched) < 20:
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 1.5))
        except Exception as e:
            print(f"[ERROR] Page {page} : {e}")
            break
    final = results[:max_items]
    if final:
        print(f"[OK] {len(final)} article(s) via API seller_id — {sum(len(i.images) for i in final)} photos.")
    return final


# ─────────────────────────────────────────────────────────────────────────────
# Point d'entrée principal
# ─────────────────────────────────────────────────────────────────────────────

def scrape_user_items_api(
    username: str,
    country: str = "fr",
    max_items: int = 50,
    delay: float = 2.0,
) -> List[ItemInput]:
    """
    Scrape les annonces d'un vendeur Vinted.
    Stratégie :
      1. HTML profil vendeur (__NEXT_DATA__ / react-on-rails)
      2. /api/v2/users/{id}/items
      3. /api/v2/catalog/items?seller_id={id} avec vérification
    """
    if not CURL_CFFI_AVAILABLE:
        print("[ERROR] curl_cffi non installé : pip install curl-cffi")
        return []

    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    print(f"[INFO] Mode scraping vendeur : {username} ({country})")
    print(f"[INFO] Scraping vendeur '{username}' sur {base}")

    api_session = _make_session(country, html_mode=False)
    user_id = _resolve_user_id(api_session, base, username)
    if user_id is None:
        print("[ERROR] Impossible de résoudre l'user_id.")
        return []

    print(f"[INFO] URL profil : {base}/member/{username} — user_id={user_id}")
    time.sleep(random.uniform(delay, delay + 1.0))

    # ── Stratégie 1 : HTML profil (__NEXT_DATA__) ────────────────
    print("[INFO] Stratégie 1 : extraction HTML profil...")
    results = _scrape_profile_html(api_session, base, username, user_id, max_items, delay)
    if results:
        return results

    # ── Stratégie 2 : /api/v2/users/{id}/items ─────────────────
    print(f"[INFO] Stratégie 2 : /api/v2/users/{user_id}/items...")
    results2: List[ItemInput] = []
    page = 1
    while len(results2) < max_items:
        try:
            r = api_session.get(
                f"{base}/api/v2/users/{user_id}/items",
                params={"page": page, "per_page": 20},
                timeout=20,
            )
            if r.status_code in (404, 403):
                print(f"[WARN] /users/{user_id}/items → {r.status_code}")
                break
            if r.status_code != 200:
                break
            data = r.json()
            raw_items = data.get("items") or data.get("data") or []
            if not raw_items:
                break
            for it in raw_items:
                results2.append(_item_from_dict(it))
            print(f"[INFO] Page {page} : {len(raw_items)} items — {len(results2)} total")
            if len(raw_items) < 20:
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 1.5))
        except Exception as e:
            print(f"[ERROR] {e}")
            break
    if results2:
        print(f"[OK] {len(results2)} article(s) via endpoint direct.")
        return results2[:max_items]

    # ── Stratégie 3 : catalog?seller_id= avec vérification ────────
    print(f"[INFO] Stratégie 3 : catalog/items?seller_id={user_id}...")
    results3 = _scrape_catalog_seller_id(api_session, base, user_id, max_items, delay)
    if results3:
        return results3

    print("[WARN] Aucun article trouvé avec toutes les stratégies.")
    print("[INFO] Astuce : vérifie que ton compte Vinted a des annonces actives publiques.")
    return []


def scrape_catalog_api(
    search_text: str,
    country: str = "fr",
    max_items: int = 50,
    delay: float = 2.0,
) -> List[ItemInput]:
    """Scrape le catalogue Vinted par recherche texte."""
    if not CURL_CFFI_AVAILABLE:
        print("[ERROR] curl_cffi non installé : pip install curl-cffi")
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
