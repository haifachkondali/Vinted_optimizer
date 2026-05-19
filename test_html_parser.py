#!/usr/bin/env python
"""Test de l'approche HTML parsing existante"""

from core.scraper import VintedScraper
import logging

logging.basicConfig(level=logging.INFO)

seller_id = 161248650
print(f"🔍 Test HTML parsing avec seller_id: {seller_id}")
print("=" * 70)

try:
    scraper = VintedScraper()
    
    # Tester d'abord une requête simple
    print("\n1️⃣  Test connexion de base...")
    # Essayer de scraper
    result = scraper.scrape_seller(seller_id)
    
    if result:
        print("✅ Scrape réussi!")
        print(f"   Items trouvés: {len(result.items)}")
        
        if result.items:
            print(f"\n   Premiers articles:")
            for item in result.items[:3]:
                print(f"   - {item.title[:50]}")
    else:
        print("❌ Aucun résultat")
        
except Exception as e:
    print(f"❌ Erreur: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
