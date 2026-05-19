#!/usr/bin/env python
from core.scraper_pro import VintedScraperPro, get_mock_seller_data

# Test le mock data
data = get_mock_seller_data(161248650)
print(f"Mock data: {len(data.get('items', []))} articles")

for item in data['items']:
    print(f"  - {item['title']}")

# Test le scraper
scraper = VintedScraperPro(use_mock=True)
print("\nScraping avec scraper_pro (mock)...")
items = scraper.scrape_and_convert(161248650, max_items=10)

print(f"\nItemInput convertis: {len(items)}")
for item in items:
    print(f"  - {item.title}")
    print(f"    Prix: {item.price} {item.currency}")
