# config.py - OMNI-SCANNER AI
# Configurações centralizadas (use .env para credenciais)

import os
from pathlib import Path
from dotenv import load_dotenv

_base = Path(__file__).resolve().parent
_env_path = _base / ".env"
_env_example = _base / ".env.example"
if _env_path.is_file():
    load_dotenv(_env_path)
else:
    load_dotenv(_env_example)


def _env(key: str, default: str = "") -> str:
    return (os.getenv(key, default) or "").strip().strip('"').strip("'")


# API-Sports (Football API v3)
API_KEY = _env("API_KEY")

# Telegram
TELEGRAM_TOKEN = _env("TELEGRAM_TOKEN") or _env("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = _env("TELEGRAM_CHAT_ID")

# Intervalo entre verificações (evitar estouro de cota)
SCAN_INTERVAL_SECONDS = int(os.getenv("SCAN_INTERVAL_SECONDS", "60"))

# --- Filtro Over 2.5 Gols ---
OVER25_MIN_MINUTE = 50
OVER25_MAX_MINUTE = 75
OVER25_MAX_GOALS = 2
OVER25_MIN_AP_PER_MINUTE = 1.1
OVER25_MIN_SHOTS_LAST_10 = 2

# --- Filtro Cantos (Escanteios) ---
CORNERS_MIN_MINUTE = 80
CORNERS_MAX_MINUTE = 90
CORNERS_MIN_PER_7_MIN = 1.0  # média de 1 escanteio a cada 7 minutos

# Bet365 (link no alerta)
BET365_VER_ODD = "Ver na Bet365"
