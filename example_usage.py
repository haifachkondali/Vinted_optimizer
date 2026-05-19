#!/usr/bin/env python
"""
Exemple d'utilisation du nouveau scraper Vinted.

Usage rapide:
    python example_usage.py
"""

from core.scraper_pro import scrape_seller

def main():
    print("\n" + "="*70)
    print("  🔍 EXEMPLE: Scraping Vendeur Vinted")
    print("="*70)
    
    seller_id = 161248650
    max_items = 2
    
    print(f"\nSeller ID: {seller_id}")
    print(f"Max items: {max_items}")
    
    # ✅ MODE MOCK - Pour tests rapides (RECOMMANDÉ en développement)
    print("\n" + "─"*70)
    print("✅ Mode MOCK (données de démonstration - instantané)")
    print("─"*70)
    
    items = scrape_seller(seller_id, max_items=max_items, use_mock=True)
    
    print(f"\n✅ Trouvé {len(items)} articles:\n")
    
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
    
    # 📝 Mode RÉEL - Décommentez pour tester avec données réelles
    # ⚠️ ATTENTION: TRÈS LENT (5+ minutes) ou timeout indefinitif!
    
    print("─"*70)
    print("⚠️  Mode RÉEL (EXTRÊMEMENT LENT - 5+ minutes ou blocage)")
    print("─"*70)
    print("""
    ❌ NON RECOMMANDÉ - Mode réel est TRÈS LENT:
    • Vinted bloque agressivement les scrapers
    • Attendre 5-10 minutes pour quelques articles
    • Risque de timeout ou blocage IP
    
    ✅ Solution: Utiliser TOUJOURS use_mock=True
    
    Si tu dois tester le réel:
    - Utilise un VPN
    - Réduis max_items à 1-2 articles
    - Sois patient (attends 10+ minutes)
    # items_real = scrape_seller(seller_id, max_items=1, use_mock=False)
    """)
    print("\n" + "="*70)
    print("✅ Exemple terminé")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()
