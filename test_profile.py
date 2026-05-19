import cloudscraper
import re
import json

scraper = cloudscraper.create_scraper()
scraper.headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'fr-FR,fr;q=0.9',
}

# Essayer d'accéder au profil
username = 'haifachkon'
country = 'fr'

print(f"\n=== TEST PROFIL {username} ===\n")

# Approach 1: Direct profile page
url = f'https://www.vinted.{country}/{username}'
print(f'[1] Essai de : {url}')
try:
    response = scraper.get(url, timeout=15, allow_redirects=True)
    print(f'    Code: {response.status_code}')
    print(f'    Taille: {len(response.text)} bytes')
    
    # Chercher userId
    patterns = [
        r'"userId"\s*:\s*(\d+)',
        r'"user_id"\s*:\s*(\d+)',
        r"'userId'\s*:\s*(\d+)",
        r"userId['\"]?:\s*(\d+)",
    ]
    
    found = False
    for pattern in patterns:
        match = re.search(pattern, response.text)
        if match:
            user_id = match.group(1)
            print(f'    ✓ FOUND userId: {user_id}')
            found = True
            break
    
    if not found:
        print(f'    ✗ userId not found')
        # Afficher un snippet du HTML
        if 'vinted' in response.text.lower():
            print(f'    [DEBUG] Page semble valide (contient "vinted")')
            # Chercher des patterns qui indiquent l'ID
            if 'userId' in response.text or 'user_id' in response.text:
                idx = response.text.find('userId') if 'userId' in response.text else response.text.find('user_id')
                print(f'    [CONTEXT] {response.text[max(0, idx-100):idx+200]}')
        
except Exception as e:
    print(f'    ERROR: {e}')

# Approach 2: API direct
print(f'\n[2] Essai API avec username: https://www.vinted.{country}/api/v2/users?search_text={username}')
try:
    api_url = f'https://www.vinted.{country}/api/v2/users?search_text={username}'
    response = scraper.get(api_url, timeout=15)
    print(f'    Code: {response.status_code}')
    if response.status_code == 200:
        data = response.json()
        print(f'    Réponse: {json.dumps(data, indent=2)[:500]}')
except Exception as e:
    print(f'    ERROR: {e}')

# Approach 3: Test simple API call
print(f'\n[3] Test API simple (status check)')
try:
    test_url = f'https://www.vinted.{country}/api/v2/users'
    response = scraper.get(test_url, timeout=15)
    print(f'    Code: {response.status_code}')
    print(f'    Response: {response.text[:200]}')
except Exception as e:
    print(f'    ERROR: {e}')

print(f'\n=== FIN TEST ===\n')
