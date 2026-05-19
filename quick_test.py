#!/usr/bin/env python
"""Test rapide du scraper API v2"""

from core.scraper_api_v2 import VintedAPIv2

print("=" * 70)
print("🧪 TEST: Initialisation du Scraper API v2")
print("=" * 70)

try:
    # Créer une session
    scraper = VintedAPIv2(country="fr")
    print("\n✅ Session créée avec succès")
    print(f"   Base URL: {scraper.base_url}")
    print(f"   API URL: {scraper.api_url}")
    print(f"   Rate limit: {scraper.rate_limit_delay}s entre les requêtes")
    
    print("\n📝 Le scraper est prêt!")
    print("\nExemples d'utilisation:")
    print("   1. Récupérer un utilisateur:")
    print("      scraper.get_user_by_id(123456789)")
    print("\n   2. Récupérer 20 articles:")
    print("      scraper.get_user_items(123456789, max_items=20)")
    print("\n   3. Scraper complet:")
    print("      result = scraper.scrape_seller(123456789, max_items=50)")
    print("      scraper.save_results(result)")
    
    print("\n⚠️  Remplace 123456789 par un seller_id réel de Vinted")
    print("\n" + "=" * 70)
    
except Exception as e:
    print(f"\n❌ Erreur: {e}")
    import traceback
    traceback.print_exc()
