#!/usr/bin/env python
"""Test les méthodes du package vinted_scraper"""

from vinted_scraper import VintedScraper
import inspect

scraper = VintedScraper(baseurl="https://www.vinted.fr")

print("Signature de search():")
print(inspect.signature(scraper.search))

print("\n" + "="*70)

print("\nDocstring de search():")
print(inspect.getdoc(scraper.search))

print("\n" + "="*70)

print("\nSignature de item():")
print(inspect.signature(scraper.item))

print("\nDocstring de item():")
print(inspect.getdoc(scraper.item))
