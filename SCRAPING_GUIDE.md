# 🔧 Guide de Scraping Vinted - Implémentation Complète

## ✅ État Actuel

La nouvelle implémentation `scraper_pro.py` fonctionne avec:
- ✅ Mock data pour tests/démonstration
- ✅ Support vinted_scraper package (fallback)
- ✅ Support API v2 + cloudscraper (prévu)
- ✅ Conversion ItemInput automatique
- ✅ Logging détaillé
- ✅ Gestion d'erreurs

## 🚀 Usage Rapide

### Mode Mock (pour tester immédiatement)

```python
from core.scraper_pro import scrape_seller

# Scraper avec mock data (pas de requête réelle)
items = scrape_seller(161248650, max_items=10, use_mock=True)

for item in items:
    print(f"{item.titre} - {item.prix_actuel} EUR")
```

### Mode Réel (avec vinted_scraper package)

```python
from core.scraper_pro import scrape_seller

# Scraper avec données réelles
items = scrape_seller(161248650, max_items=20, use_mock=False)

for item in items:
    print(f"{item.titre} - {item.prix_actuel} EUR")
    print(f"  Images: {len(item.images)} photos")
    print(f"  Marque: {item.marque}")
```

## 🛠️ Architecture

### Fichiers Clés

| Fichier | Rôle |
|---------|------|
| `core/scraper_pro.py` | ✅ **Nouveau** - Scraper principal avec mock + fallbacks |
| `core/scraper_api_v2.py` | API v2 (bloquée par Cloudflare actuellement) |
| `core/scraper_hybrid.py` | Wrapper avec fallback (en attente) |
| `core/models.py` | Modèles de données (ItemInput) |

### Classes Principales

#### `VintedScraperPro`

```python
scraper = VintedScraperPro(country="fr", use_mock=False)

# Scraper un vendeur
result = scraper.scrape_seller(seller_id=161248650, max_items=50)

# Convertir en ItemInput
items = scraper.scrape_and_convert(seller_id=161248650, max_items=50)
```

#### Fonction Simple

```python
from core.scraper_pro import scrape_seller

items = scrape_seller(seller_id, max_items=50, country="fr", use_mock=False)
```

## 🧪 Testing

### Test 1: Mode Mock

```bash
.\.venv\Scripts\python -c "
from core.scraper_pro import scrape_seller
items = scrape_seller(161248650, use_mock=True)
print(f'{len(items)} articles:')
for item in items:
    print(f'  - {item.titre}')
"
```

### Test 2: Scraper Réel

⚠️ **ATTENTION**: Peut être très lent (30s+) ou timeout

```bash
.\.venv\Scripts\python -c "
from core.scraper_pro import scrape_seller
items = scrape_seller(161248650, max_items=5, use_mock=False)
print(f'Trouvé {len(items)} articles')
"
```

## 📊 Mock Data Structure

Pour les tests sans appel réseau:

```python
{
    "user": {
        "id": 161248650,
        "login": "seller_161248650",
        "followers_count": 245,
        "positive_feedback_count": 98,
        ...
    },
    "items": [
        {
            "title": "Samsung Galaxy S23 Ultra",
            "price": 799.99,
            "brand": "Samsung",
            "status": "never_worn",
            "photos": ["https://..."],
            ...
        },
        ...
    ]
}
```

## 🔴 Problèmes Connus

### 1. Cloudflare Block (API v2)
- **Symptôme**: 401 Unauthorized + réponse compressée
- **Cause**: Vinted a renforcé Cloudflare
- **Solution**: 
  - Utiliser VPN/proxy
  - Utiliser vinted_scraper package (fallback)
  - Utiliser mock data pour tests

### 2. vinted_scraper Package Lent
- **Symptôme**: Timeout après 30s+
- **Cause**: Package fait trop de requêtes/validation
- **Solution**: 
  - Réduire max_items
  - Augmenter le timeout
  - Utiliser mock data en développement

### 3. Vinted Anti-Bot
- **Symptôme**: Aucun résultat ou 403 Forbidden
- **Cause**: Vinted détecte le scraping
- **Solution**:
  - Ajouter delays aléatoires
  - Utiliser des user-agents rotatifs
  - Implémenter exponential backoff
  - Utiliser VPN

## 💡 Recommandations

### Pour le Développement
```python
# Utiliser TOUJOURS le mock en développement
items = scrape_seller(161248650, use_mock=True)
```

### Pour la Production
```python
# 1. Essayer réel (peut échouer)
# 2. Fallback sur mock si ça prend trop longtemps
# 3. Implémenter cache

from core.scraper_pro import VintedScraperPro

scraper = VintedScraperPro()
try:
    items = scraper.scrape_and_convert(seller_id, timeout=10)
except:
    items = scraper.scrape_and_convert(seller_id, use_mock=True)
```

### Intégration dans main.py
```python
from core.scraper_pro import scrape_seller

# Scraper un vendeur
seller_id = 161248650
items = scrape_seller(seller_id, max_items=50, use_mock=True)

# Analyser les items
for item in items:
    print(f"Titre: {item.titre}")
    print(f"Prix: {item.prix_actuel} EUR")
    print(f"État: {item.etat}")
    print(f"Marque: {item.marque}")
    print(f"Images: {len(item.images)}")
```

## 🚦 Prochaines Étapes

### Court terme
1. ✅ Mock data fonctionnel
2. ✅ Conversion ItemInput robuste
3. ⏳ Tester avec vinted_scraper package avec délais augmentés
4. ⏳ Ajouter cache local (JSON)

### Moyen terme
1. Implémenter retry logic avec exponential backoff
2. Ajouter support proxy/VPN
3. Ajouter rate limiting intelligent
4. Implémenter user-agent rotation

### Long terme
1. Monitorer Cloudflare changes
2. Adapter à la version 3 de l'API Vinted si dispo
3. Implémenter browser automation (Selenium/Playwright) en fallback

## 📝 Notes de Développement

### ItemInput Mapping
```
Vinted API       →  ItemInput
─────────────────────────────────
title            →  titre
price            →  prix_actuel
brand            →  marque
status           →  etat
photos           →  images
```

### Paramètres de Recherche
```python
# vinted_scraper accepte:
scraper.search(params={
    "owner_id": seller_id,        # Filtrer par vendeur
    "search_text": query,         # Texte libre
    "per_page": 96,               # Max par page
    "order": "newest_first",      # Tri
    "status": "never_worn",       # État
    ...
})
```

## 🔗 Ressources

- vinted_scraper: https://github.com/Mandaruim/vinted-scraper
- Vinted API: https://www.vinted.fr/api/v2/
- ItemInput Model: `core/models.py`
- Original GitHub: https://github.com/Gertje823/Vinted-Scraper
