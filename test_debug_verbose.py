#!/usr/bin/env python
import logging
logging.basicConfig(level=logging.DEBUG)

from core.scraper_pro import VintedScraperPro

scraper = VintedScraperPro(use_mock=True)
print("Calling scrape_and_convert...")
items = scraper.scrape_and_convert(161248650, max_items=10)

print(f"\nResult: {len(items)} ItemInput objects")
for item in items:
    print(f"  - {item.titre} ({item.prix_actuel} EUR)")
