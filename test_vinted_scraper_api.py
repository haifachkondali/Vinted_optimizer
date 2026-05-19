#!/usr/bin/env python
"""Test syntax du package vinted_scraper"""

from vinted_scraper import VintedScraper

# Vérifier les paramètres
import inspect

print("Signature de VintedScraper.__init__:")
print(inspect.signature(VintedScraper.__init__))

print("\n" + "="*70)

# Essayer les syntaxes possibles
print("\n1️⃣  Test 1: VintedScraper avec baseurl")
try:
    scraper = VintedScraper(baseurl="https://www.vinted.fr")
    print("✅ Fonctionne!")
    print(f"   Type: {type(scraper)}")
    
    # Afficher les méthodes
    print("\n2️⃣  Méthodes disponibles:")
    methods = [m for m in dir(scraper) if not m.startswith('_')]
    for m in methods[:15]:
        print(f"   - {m}")
    
    # Chercher la méthode pour récupérer par user ID
    if 'search_by_user_id' in methods:
        print("\n3️⃣  Test search_by_user_id:")
        # Help sur cette méthode
        print(inspect.signature(scraper.search_by_user_id))
        
except Exception as e:
    print(f"❌ Erreur: {e}")
    import traceback
    traceback.print_exc()

