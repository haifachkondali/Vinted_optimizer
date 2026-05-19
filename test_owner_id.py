#!/usr/bin/env python
"""Test scraper vendeur avec vinted_scraper package"""

from vinted_scraper import VintedScraper
import json

seller_id = 161248650

print(f"🔍 Scraping seller {seller_id} avec vinted_scraper...")
print("=" * 70)

try:
    scraper = VintedScraper(baseurl="https://www.vinted.fr")
    
    # Rechercher les items du vendeur en utilisant owner_id
    print(f"\n1️⃣  Recherche des articles...")
    items = scraper.search(params={"owner_id": seller_id})
    
    if items:
        print(f"✅ {len(items)} articles trouvés!")
        
        for i, item in enumerate(items[:5], 1):
            print(f"\n   Article {i}:")
            print(f"   - Titre: {item.title[:50]}")
            print(f"   - Prix: {item.price} {item.currency}")
            print(f"   - Status: {item.status}")
            print(f"   - ID: {item.id}")
    else:
        print("❌ Aucun article trouvé")
        
except Exception as e:
    print(f"❌ Erreur: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
