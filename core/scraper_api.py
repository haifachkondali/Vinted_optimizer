"""
Scraper Vinted via API v2 interne — curl_cffi pour bypass Datadome.
Requis : pip install curl-cffi
"""
from __future__ import annotations
import time
import random
import json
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
                print(f"[OK] Profil trouvé (endpoint direct) : {login} (id={uid})")
                return uid
    except Exception as e:
        print(f"[DEBUG] Endpoint direct échoué : {e}")

    try:
        r = session.get(f"{base}/api/v2/users", params={"search_text": username}, timeout=20)
        print(f"[DEBUG] /api/v2/users?search_text={username} → HTTP {r.status_code}")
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
        print(f"[ERROR] {e}")
        return None


def scrape_user_items_api(
    username: str,
    country: str = "fr",
    max_items: int = 50,
    delay: float = 2.0,
) -> List[ItemInput]:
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
    page = 1

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/users/{user_id}/items",
                params={"page": page, "per_page": 20},
                timeout=20,
            )
            if r.status_code == 404:
                print(f"[WARN] /users/{user_id}/items → 404 — fallback catalog")
                return _scrape_user_via_catalog(session, base, user_id, max_items, delay)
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
    print(f"[OK] {len(final)} article(s) récupéré(s) — {sum(len(i.images) for i in final)} photos au total.")
    return final


def _scrape_user_via_catalog(
    session,
    base: str,
    user_id: int,
    max_items: int,
    delay: float,
) -> List[ItemInput]:
    """
    Fallback catalog — affiche la structure JSON du premier item
    pour identifier le bon champ vendeur, puis filtre.
    """
    print(f"[INFO] Fallback catalog — user_id={user_id}")
    results: List[ItemInput] = []
    page = 1
    _debug_printed = False

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={
                    "user_id":  user_id,
                    "page":     page,
                    "per_page": 96,
                    "order":    "newest_first",
                },
                timeout=20,
            )
            if r.status_code != 200:
                print(f"[WARN] HTTP {r.status_code}, arrêt.")
                break

            data = r.json()
            raw_items = data.get("items", [])
            if not raw_items:
                break

            # ── DEBUG : affiche les clés du premier item pour trouver le champ vendeur ──
            if not _debug_printed:
                first = raw_items[0]
                print(f"[DEBUG] Clés d'un item : {list(first.keys())}")
                # Cherche automatiquement les champs qui ressemblent à un ID vendeur
                for key in ["user", "seller", "user_id", "seller_id", "owner"]:
                    val = first.get(key)
                    if val is not None:
                        print(f"[DEBUG] Champ '{key}' = {json.dumps(val)[:200]}")
                _debug_printed = True

            # Tentative de filtrage sur tous les champs possibles
            for it in raw_items:
                found_id = (
                    (it.get("user") or {}).get("id")
                    or (it.get("seller") or {}).get("id")
                    or it.get("user_id")
                    or it.get("seller_id")
                    or (it.get("owner") or {}).get("id")
                )
                if found_id == user_id:
                    results.append(_item_from_dict(it))

            total_photos = sum(len(i.images) for i in results)
            print(f"[INFO] Page {page} : {len(raw_items)} bruts → {len(results)} filtrés ({total_photos} photos)")

            pagination = data.get("pagination", {})
            if page >= pagination.get("total_pages", 1):
                break
            page += 1
            time.sleep(random.uniform(delay, delay + 2.0))

        except Exception as e:
            print(f"[ERROR] Page {page} : {e}")
            break

    final = results[:max_items]
    print(f"[OK] {len(final)} article(s) filtrés — {sum(len(i.images) for i in final)} photos au total.")
    return final


def scrape_catalog_api(
    search_text: str,
    country: str = "fr",
    max_items: int = 50,
    delay: float = 2.0,
) -> List[ItemInput]:
    if not CURL_CFFI_AVAILABLE:
        print("[ERROR] curl_cffi non installé. Lance : pip install curl-cffi")
        return []

    base = VINTED_DOMAINS.get(country, VINTED_DOMAINS["fr"])
    print(f"[INFO] Recherche catalogue '{search_text}' sur {base}")
    session = _make_session(country)
    results: List[ItemInput] = []
    page = 1
    per_page = min(max_items, 96)

    while len(results) < max_items:
        try:
            r = session.get(
                f"{base}/api/v2/catalog/items",
                params={"search_text": search_text, "page": page, "per_page": per_page, "order": "newest_first"},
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
