"""
Client Gemini AI — génère titres ET description en un seul appel par article.
Clé API gratuite sur : https://aistudio.google.com/app/apikey

Modèle : gemini-2.0-flash  →  15 req/min en Free Tier (vs 5 pour 2.5-flash)
Stratégie : 1 seul prompt par article (titres + description ensemble)
             + délai automatique pour rester sous la limite.
"""

from __future__ import annotations
import os
import time
import json
import re
from typing import List, Optional, Tuple

try:
    from google import genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

from .models import ItemInput

# Modèle et délai calibrés pour le Free Tier
_MODEL       = "gemini-2.0-flash"
_DELAY_SEC   = 5.0   # 5s entre articles = max 12 req/min < limite 15 req/min


def _get_client() -> Optional[object]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or not GEMINI_AVAILABLE:
        return None
    try:
        return genai.Client(api_key=key)
    except Exception as e:
        print(f"⚠️  Erreur création client Gemini : {e}")
        return None


def gemini_analyze_item(
    item: ItemInput,
    brand: str,
    category: str,
) -> Tuple[Optional[List[str]], Optional[str]]:
    """
    Génère titres + description en UN SEUL appel API Gemini.
    Retourne (titres, description) — l'un ou l'autre peut être None si erreur.

    Remplace les 2 fonctions séparées gemini_build_titles / gemini_rewrite_description
    qui doublaient la consommation de quota.
    """
    client = _get_client()
    if not client:
        return None, None

    prompt = f"""Tu es un expert en vente de vêtements sur Vinted.
Analyse cet article et génère en UNE SEULE réponse JSON :

Article :
- Marque : {brand}
- Catégorie : {category}
- État : {item.etat or 'non précisé'}
- Prix : {item.prix_actuel or 'non précisé'} €
- Titre actuel : {item.titre}
- Description actuelle : {item.description or 'aucune'}

Réponds UNIQUEMENT avec ce JSON (sans markdown, sans texte autour) :
{{
  "titres": [
    "titre optimisé 1 (max 80 caractères, marque + type + état + mot-clé tendance)",
    "titre optimisé 2",
    "titre optimisé 3"
  ],
  "description": "description accrocheuse max 180 mots, commence par un emoji, ton conversationnel, termine par une invitation à faire une offre, uniquement en français"
}}"""

    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model=_MODEL,
                contents=prompt,
            )
            raw = response.text.strip()

            # Nettoie les balises markdown si présentes
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)

            data    = json.loads(raw)
            titres  = data.get("titres", [])
            desc    = data.get("description", "").strip()

            titres = [t.strip() for t in titres if t.strip()][:3]
            return titres or None, desc or None

        except json.JSONDecodeError:
            # Gemini a répondu mais pas en JSON valide — on extrait ce qu'on peut
            lines = [l.strip() for l in raw.splitlines() if l.strip()]
            titres = [l for l in lines if len(l) <= 80][:3]
            return titres or None, None

        except Exception as e:
            err = str(e)
            # Rate limit → attend le délai suggéré puis réessaie
            if "429" in err or "RESOURCE_EXHAUSTED" in err:
                wait = _extract_retry_delay(err)
                print(f"⚠️  Gemini quota — attente {wait}s (tentative {attempt+1}/{max_retries})")
                time.sleep(wait)
            elif "503" in err or "UNAVAILABLE" in err:
                print(f"⚠️  Gemini indisponible — attente 10s (tentative {attempt+1}/{max_retries})")
                time.sleep(10)
            else:
                print(f"⚠️  Gemini erreur : {e}")
                return None, None

    print("⚠️  Gemini : quota dépassé sur tous les essais, article ignoré.")
    return None, None


def _extract_retry_delay(error_str: str, default: float = 65.0) -> float:
    """Extrait le retryDelay depuis le message d'erreur Gemini."""
    match = re.search(r"retryDelay['\"]:\s*['\"](\d+)", error_str)
    if match:
        return float(match.group(1)) + 2
    return default


def gemini_rewrite_description(
    item: ItemInput,
    brand: str,
    category: str,
) -> Optional[str]:
    """Compatibilité ascendante — utilise le nouvel appel unique."""
    _, desc = gemini_analyze_item(item, brand, category)
    time.sleep(_DELAY_SEC)
    return desc


def gemini_build_titles(
    item: ItemInput,
    brand: str,
    category: str,
) -> Optional[List[str]]:
    """Compatibilité ascendante — utilise le nouvel appel unique."""
    titres, _ = gemini_analyze_item(item, brand, category)
    time.sleep(_DELAY_SEC)
    return titres


def gemini_available() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip()) and GEMINI_AVAILABLE
