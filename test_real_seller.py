#!/usr/bin/env python
"""Test avec le seller_id réel: 161248650"""

from core.scraper_api_v2 import VintedAPIv2

seller_id = 161248650
print(f"🔍 Test avec seller_id: {seller_id}")
print("=" * 70)

try:
    scraper = VintedAPIv2('fr')
    
    # Récupérer l'utilisateur
    print("\n1️⃣  Récupération des infos utilisateur...")
    user = scraper.get_user_by_id(seller_id)
    
    if user:
        print("✅ Utilisateur trouvé!")
        print(f"   Nom: {user.get('login', 'N/A')}")
        print(f"   ID: {user.get('id')}")
        print(f"   Followers: {user.get('followers_count', 0)}")
        print(f"   Items donnés: {user.get('given_item_count', 0)}")
        print(f"   Items reçus: {user.get('taken_item_count', 0)}")
        print(f"   Feedback positif: {user.get('positive_feedback_count', 0)}")
        
        # Récupérer ses articles
        print("\n2️⃣  Récupération des articles...")
        items = scraper.get_user_items(seller_id, max_items=10)
        
        if items:
            print(f"✅ {len(items)} articles trouvés:")
            for i, item in enumerate(items[:5], 1):
                price = item.get('price', {})
                print(f"   {i}. {item.get('title', 'N/A')[:45]}")
                print(f"      Prix: {price.get('amount')} {price.get('currency_code')}")
                print(f"      Status: {item.get('status')}")
        else:
            print("❌ Pas d'articles trouvés")
        
        # Scraper complet
        print("\n3️⃣  Scraper complet...")
        result = scraper.scrape_seller(seller_id, max_items=20)
        
        if result:
            print("✅ Scrape réussi!")
            filepath = scraper.save_results(result)
            print(f"   Sauvegardé: {filepath}")
            print(f"   Articles: {result['item_count']}")
    else:
        print("❌ Utilisateur non trouvé")
        
except Exception as e:
    print(f"❌ Erreur: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
