#!/usr/bin/env python
"""Test du scraper hybrid avec fallback"""

from core.scraper_hybrid import VintedScraperWithFallback

seller_id = 161248650
print(f"🔍 Test du scraper hybrid avec seller_id: {seller_id}")
print("=" * 70)

try:
    scraper = VintedScraperWithFallback("fr")
    
    result = scraper.scrape_seller(seller_id, max_items=10)
    
    if result:
        print("✅ Scrape réussi!")
        print(f"   Vendeur: {result['user'].get('login', 'N/A')}")
        print(f"   ID: {result['user'].get('id')}")
        print(f"   Articles trouvés: {result.get('item_count', 0)}")
        print(f"   Méthode: {result.get('method', 'API v2')}")
        
        if result.get('items'):
            print(f"\n   Premiers articles:")
            for item in result['items'][:3]:
                if hasattr(item, 'title'):
                    print(f"   - {item.title[:50]}")
                elif isinstance(item, dict):
                    print(f"   - {item.get('title', 'N/A')[:50]}")
    else:
        print("❌ Scrape échoué")
        
except Exception as e:
    print(f"❌ Erreur: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
