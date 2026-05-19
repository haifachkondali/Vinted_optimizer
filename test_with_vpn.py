#!/usr/bin/env python
"""
Test du scraper avec VPN/Proxy.

⚠️ AVANT DE LANCER:
1. Active ta VPN (NordVPN, ExpressVPN, etc.)
2. Vérifie que tu es bien connecté
3. Lance ce script

Si tu utilises un proxy HTTP spécifique:
    python test_with_vpn.py --proxy "http://proxy.com:8080"
"""

import time
import sys
from core.scraper_pro import VintedScraperPro

def main():
    print("\n" + "="*70)
    print("  🌐 TEST AVEC VPN/PROXY")
    print("="*70)
    
    seller_id = 161248650
    max_items = 5
    
    print(f"\n📍 Seller ID: {seller_id}")
    print(f"📊 Max items: {max_items}")
    
    # Parse les arguments
    proxy = None
    if "--proxy" in sys.argv:
        idx = sys.argv.index("--proxy")
        if idx + 1 < len(sys.argv):
            proxy = sys.argv[idx + 1]
    
    if proxy:
        print(f"🌐 Proxy: {proxy}")
    else:
        print("🌐 Aucun proxy spécifié (tu dois avoir une VPN activée)")
    
    print(f"\n⏳ Attendre... (5-10 minutes)\n")
    
    start_time = time.time()
    
    try:
        # Créer le scraper avec proxy optionnel
        print("🔄 Scraping en cours...")
        scraper = VintedScraperPro(country="fr", use_mock=False, proxy=proxy)
        
        # Note: vinted_scraper n'a pas de support proxy direct
        # Si tu uses un proxy, configure-le au niveau système (Windows VPN)
        items = scraper.scrape_and_convert(seller_id, max_items=max_items)
        
        elapsed = time.time() - start_time
        
        if items:
            print(f"\n✅ SUCCÈS! ({elapsed:.1f}s)")
            print(f"\n🎉 Trouvé {len(items)} articles:\n")
            
            for i, item in enumerate(items, 1):
                print(f"{i}. {item.titre}")
                print(f"   💰 Prix: {item.prix_actuel} EUR")
                if item.marque:
                    print(f"   🏷️  Marque: {item.marque}")
                if item.etat:
                    print(f"   ✨ État: {item.etat}")
                print()
        else:
            print(f"\n⚠️  Aucun article trouvé (VPN peut être bloquée par Vinted)")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Annulé par l'utilisateur")
    except Exception as e:
        print(f"\n❌ Erreur: {e}")
        print("\nSolutions:")
        print("1. Vérify que ta VPN est activée")
        print("2. Essaie une autre VPN (NordVPN, ExpressVPN)")
        print("3. Utilise le mock mode: use_mock=True")
        import traceback
        traceback.print_exc()
    
    print("\n" + "="*70 + "\n")


if __name__ == "__main__":
    main()
