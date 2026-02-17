# Verifica se o token do Telegram está correto e ajuda a obter o Chat ID.
# Execute: python check_telegram.py

import os
from dotenv import load_dotenv

load_dotenv()

token = (os.getenv("TELEGRAM_BOT_TOKEN", "") or "").strip().strip('"').strip("'")

if not token:
    print("ERRO: TELEGRAM_BOT_TOKEN não está no .env")
    print("Adicione no .env: TELEGRAM_BOT_TOKEN=seu_token_do_botfather")
    exit(1)

print("Token carregado (primeiros 10 chars):", token[:10] + "..." if len(token) > 10 else token)
print()

# Testa a API do Telegram
try:
    import urllib.request
    url = f"https://api.telegram.org/bot{token}/getMe"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = resp.read().decode()
        if '"ok":true' in data:
            print("OK: Token válido! O bot foi encontrado.")
            print()
            print("Para obter o CHAT_ID:")
            print("1. Abra o Telegram e envie /start ou 'oi' para o seu bot")
            print("2. Depois execute este script de novo OU acesse no navegador:")
            print(f"   https://api.telegram.org/bot{token}/getUpdates")
            print("3. Na resposta, procure 'chat':{'id': 123456789} - esse número é o TELEGRAM_CHAT_ID")
            print()
            print("No .env adicione: TELEGRAM_CHAT_ID=123456789 (com o número que você encontrou)")
        else:
            print("Resposta inesperada:", data[:200])
except urllib.error.HTTPError as e:
    if e.code == 404:
        print("ERRO 404: Token inválido ou bot não existe.")
        print()
        print("O que fazer:")
        print("1. Abra o Telegram e procure por @BotFather")
        print("2. Envie /newbot (ou /mybots e escolha o bot)")
        print("3. Copie o token que ele te passar (formato: 123456789:ABCdefGHI...)")
        print("4. No .env coloque UMA linha, SEM aspas e SEM espaço:")
        print("   TELEGRAM_BOT_TOKEN=123456789:ABCdefGHI...")
        print("5. Salve o .env e execute: python check_telegram.py")
    else:
        print("Erro HTTP:", e.code, e.reason)
except Exception as e:
    print("Erro:", e)
