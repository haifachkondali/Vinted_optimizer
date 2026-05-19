"""
Client Gemini AI — génère titres ET description en un seul appel par article.
Clé API gratuite : https://aistudio.google.com/app/apikey

Stratégie modèles (par ordre de tentative) :
  1. gemini-2.0-flash     → 15 req/min Free Tier (modèle le plus récent)
  2. gemini-1.5-flash     → 15 req/min Free Tier (fallback garanti sur toutes les clés)
  3. gemini-1.5-flash-8b  → 15 req/min Free Tier (fallback ultime, plus léger)

Si le modèle préféré retourne 429/404, on bascule automatiquement sur le suivant.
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

# Cascade de modèles — le premier disponible sur ta clé sera utilisé pour toute la session
_MODEL_CASCADE = [
    "gemini-2.0-flash",
    "gemini-1.5-flash",
    "gemini-1.5-flash-8b",
]
_DELAY_SEC = 5.0   # 5s entre articles = ~12 req/min < limite 15 req/min
_active_model: Optional[str] = None  # Mémorise le modèle qui fonctionne


def _get_client() -> Optional[object]:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or not GEMINI_AVAILABLE:
        return None
    try:
        return genai.Client(api_key=key)
    except Exception as e:
        print(f"⚠️  Erreur création client Gemini : {e}")
        return None


def _call_gemini(client, model: str, prompt: str) -> str:
    """Appel brut Gemini — lève une exception si échec."""
    response = client.models.generate_content(model=model, contents=prompt)
    return response.text.strip()


def _parse_gemini_response(raw: str) -> Tuple[Optional[List[str]], Optional[str]]:
    """Parse la réponse JSON de Gemini en (titres, description)."""
    # Nettoie les balises markdown si présentes
    clean = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.MULTILINE)
    clean = re.sub(r"\s*```$", "", clean, flags=re.MULTILINE)

    try:
        data   = json.loads(clean)
        titres = [t.strip() for t in data.get("titres", []) if t.strip()][:3]
        desc   = data.get("description", "").strip()
        return titres or None, desc or None
    except json.JSONDecodeError:
        # Fallback : extrait les lignes courtes comme titres
        lines  = [l.strip() for l in clean.splitlines() if l.strip()]
        titres = [l for l in lines if len(l) <= 80][:3]
        return titres or None, None


def gemini_analyze_item(
    item: ItemInput,
    brand: str,
    category: str,
) -> Tuple[Optional[List[str]], Optional[str]]:
    """
    Génère titres + description en UN SEUL appel API.
    Essaie automatiquement les modèles en cascade si le premier est indisponible.
    Retourne (titres, description).
    """
    global _active_model
    client = _get_client()
    if not client:
        return None, None

    prompt = (
        "Tu es un expert en vente de vêtements sur Vinted.\n"
        "Analyse cet article et génère en UNE SEULE réponse JSON :\n\n"
        f"- Marque : {brand}\n"
        f"- Catégorie : {category}\n"
        f"- État : {item.etat or 'non précisé'}\n"
        f"- Prix : {item.prix_actuel or 'non précisé'} €\n"
        f"- Titre actuel : {item.titre}\n"
        f"- Description actuelle : {item.description or 'aucune'}\n\n"
        "Réponds UNIQUEMENT avec ce JSON (sans markdown, sans texte autour) :\n"
        "{\n"
        '  "titres": [\n'
        '    "titre 1 (max 80 caractères, marque + type + état + mot-clé tendance)",\n'
        '    "titre 2",\n'
        '    "titre 3"\n'
        "  ],\n"
        '  "description": "max 180 mots, commence par emoji, ton conversationnel, termine par invitation à faire offre"\n'
        "}"
    )

    # Si on a déjà un modèle qui marche, on l'utilise directement
    models_to_try = ([_active_model] + [m for m in _MODEL_CASCADE if m != _active_model]
                     if _active_model else _MODEL_CASCADE)

    for model in models_to_try:
        for attempt in range(3):
            try:
                raw = _call_gemini(client, model, prompt)
                titres, desc = _parse_gemini_response(raw)

                # Modèle confirmé fonctionnel — on mémorise
                if _active_model != model:
                    print(f"[✓ Gemini] Modèle actif : {model}")
                    _active_model = model

                time.sleep(_DELAY_SEC)
                return titres, desc

            except Exception as e:
                err = str(e)

                if "429" in err or "RESOURCE_EXHAUSTED" in err:
                    wait = _extract_retry_delay(err)
                    print(f"⚠️  {model} quota — attente {wait}s (tentative {attempt+1}/3)")
                    time.sleep(wait)

                elif "404" in err or "NOT_FOUND" in err or "not found" in err.lower():
                    # Modèle non disponible sur cette clé → essaie le suivant
                    print(f"⚠️  {model} non disponible sur ta clé — essai du modèle suivant")
                    break  # sort de la boucle attempt, passe au modèle suivant

                elif "503" in err or "UNAVAILABLE" in err:
                    print(f"⚠️  {model} indisponible — attente 10s (tentative {attempt+1}/3)")
                    time.sleep(10)

                else:
                    print(f"⚠️  Gemini erreur ({model}) : {e}")
                    return None, None

    print("⚠️  Tous les modèles Gemini épuisés, article ignoré.")
    return None, None


def _extract_retry_delay(error_str: str, default: float = 65.0) -> float:
    """Extrait le retryDelay depuis le message d'erreur Gemini."""
    match = re.search(r"retryDelay['\"]:\s*['\"](\d+)", error_str)
    return float(match.group(1)) + 2 if match else default


# ── Compatibilité ascendante ────────────────────────────────────────────

def gemini_rewrite_description(item: ItemInput, brand: str, category: str) -> Optional[str]:
    _, desc = gemini_analyze_item(item, brand, category)
    return desc


def gemini_build_titles(item: ItemInput, brand: str, category: str) -> Optional[List[str]]:
    titres, _ = gemini_analyze_item(item, brand, category)
    return titres


def gemini_available() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip()) and GEMINI_AVAILABLE
