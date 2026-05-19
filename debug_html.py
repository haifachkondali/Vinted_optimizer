"""
Script de debug : telecharge la page profil et sauvegarde le HTML
pour identifier la structure exacte des donnees embarquees.

Usage : python debug_html.py
"""
import re
import json
from curl_cffi import requests as cffi_requests

BASE = "https://www.vinted.fr"
USER_ID = 161248650
USERNAME = "haifachkon"

HTML_HEADERS = {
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

print("[1] Warm-up session...")
session = cffi_requests.Session(impersonate="chrome131")
session.headers.update(HTML_HEADERS)
session.get(BASE, timeout=15)
print("    OK")

url = f"{BASE}/member/{USER_ID}/items"
print(f"[2] GET {url}")
r = session.get(url, timeout=25)
print(f"    HTTP {r.status_code} | {len(r.text)} caracteres")

# Sauvegarde HTML complet
with open("debug_profile.html", "w", encoding="utf-8") as f:
    f.write(r.text)
print("[3] HTML sauvegarde dans debug_profile.html")

# Cherche les balises script
scripts = re.findall(r'<script[^>]*>(.*?)</script>', r.text, re.DOTALL)
print(f"[4] Nombre de balises <script> : {len(scripts)}")

# Cherche __NEXT_DATA__
next_data = re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', r.text, re.DOTALL)
if next_data:
    print("[5] __NEXT_DATA__ TROUVE !")
    raw = next_data.group(1).strip()
    print(f"    Taille : {len(raw)} caracteres")
    try:
        data = json.loads(raw)
        # Sauvegarde JSON formatte
        with open("debug_next_data.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("    Sauvegarde dans debug_next_data.json")
        # Affiche les cles de premier niveau
        print(f"    Cles top-level : {list(data.keys())}")
        if "props" in data:
            props = data["props"]
            print(f"    props.keys() : {list(props.keys())[:10]}")
            if "pageProps" in props:
                pp = props["pageProps"]
                print(f"    pageProps.keys() : {list(pp.keys())[:10]}")
    except Exception as e:
        print(f"    Erreur JSON : {e}")
else:
    print("[5] __NEXT_DATA__ NON TROUVE")

# Cherche react-on-rails
ror = re.findall(r'data-js-react-on-rails-store=["\']([^"\']+)["\']', r.text)
if ror:
    print(f"[6] react-on-rails stores : {ror}")
else:
    print("[6] react-on-rails : non trouve")

# Cherche seller_id dans le HTML
occurrences = [m.start() for m in re.finditer(str(USER_ID), r.text)]
print(f"[7] Occurrences de {USER_ID} dans le HTML : {len(occurrences)}")
if occurrences:
    # Affiche le contexte autour de la 1ere occurrence
    idx = occurrences[0]
    print(f"    Contexte[0] : ...{r.text[max(0,idx-80):idx+80]}...")

# Cherche les patterns JSON avec items
item_patterns = re.findall(r'"items"\s*:\s*\[', r.text)
print(f"[8] Patterns \"items\":[  dans le HTML : {len(item_patterns)}")

# Affiche les IDs des balises script
script_ids = re.findall(r'<script[^>]+id=["\']([^"\']+)["\']', r.text)
print(f"[9] IDs des balises script : {script_ids}")

print("\nDone. Ouvre debug_next_data.json ou debug_profile.html pour inspecter.")
