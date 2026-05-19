#!/usr/bin/env python
"""
Test du mode RÉEL du scraper Vinted.

⚠️ ATTENTION: Va prendre 5-10 minutes!
"""

import time
from core.scraper_pro import scrape_seller

print("\n" + "="*70)
print("  🔄 TEST MODE RÉEL - Scraping vrai articles Vinted")
print("="*70)

seller_id = 161248650
max_items = 5

print(f"\n📍 Seller ID: {seller_id}")
print(f"📊 Max items: {max_items}")
print(f"\n⏳ Attendre 5-10 minutes...\n")

start_time = time.time()

try:
    print("🔄 Scraping en cours...")
    items = scrape_seller(seller_id, max_items=max_items, use_mock=False)
    
    elapsed = time.time() - start_time
    
    print(f"\n✅ SUCCÈS! ({elapsed:.1f}s)")
    print(f"\n🎉 Trouvé {len(items)} articles réels:\n")
    
    for i, item in enumerate(items, 1):
        print(f"{i}. {item.titre}")
        print(f"   💰 Prix: {item.prix_actuel} EUR")
        if item.marque:
            print(f"   🏷️  Marque: {item.marque}")
        if item.etat:
            print(f"   ✨ État: {item.etat}")
        if item.images:
            print(f"   📸 Photos: {len(item.images)}")
        print()
    
except KeyboardInterrupt:
    print("\n\n⚠️  Annulé par l'utilisateur")
    
except Exception as e:
    print(f"\n❌ Erreur: {e}")
    import traceback
    traceback.print_exc()

print("="*70 + "\n")
