# bot.py
# Loop principal assíncrono: coleta jogos a cada N segundos, analisa e envia alertas no Telegram.

import asyncio
import logging
import os
import sys

from dotenv import load_dotenv

# Carrega .env na pasta do script; se não existir, usa .env.example
_script_dir = os.path.dirname(os.path.abspath(__file__))
_env_file = os.path.join(_script_dir, ".env")
_env_example = os.path.join(_script_dir, ".env.example")
if os.path.isfile(_env_file):
    load_dotenv(_env_file)
else:
    load_dotenv(_env_example)

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("bot")

# Importações dos módulos do projeto
from analyzer import run_analysis
from config import (
    BETSAPI_KEY,
    MIN_PROBABILITY_ALERT,
    SCAN_INTERVAL_SECONDS,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    USE_API,
    USE_MOCK,
)
from scanner import get_live_games
from telegram_sender import send_alerts

# Evitar duplicar alertas: conjunto de (event_id, tipo) já enviados neste período
_sent_this_run: set = set()
# Limpar a cada N ciclos para permitir re-alertas se o jogo continuar qualificado
_CLEAR_SENT_EVERY_N_CYCLES = 10


async def run_cycle(use_mock: bool = False) -> None:
    """
    Um ciclo: buscar jogos -> analisar -> enviar alertas (evitando duplicatas).
    """
    global _sent_this_run  # noqa: PLW0603

    try:
        games = await get_live_games(
            use_api=USE_API,
            api_key=BETSAPI_KEY or "",
            use_mock=USE_MOCK or use_mock,
        )
    except Exception as e:
        logger.warning("Falha ao obter jogos: %s", e)
        return

    if not games:
        logger.debug("Nenhum jogo ao vivo neste ciclo.")
        return

    logger.info("Jogos ao vivo: %d. Analisando filtros e probabilidades.", len(games))

    over25_signals, corners_signals = run_analysis(
        games,
        min_prob_over25=MIN_PROBABILITY_ALERT,
        min_prob_corners=MIN_PROBABILITY_ALERT,
    )

    # Deduplicação: só envia se (event_id, tipo) ainda não foi enviado neste bloco
    to_send_over25 = []
    to_send_corners = []
    for s in over25_signals:
        key = (s.game.event_id or f"{s.game.home_team}_{s.game.away_team}", "over25")
        if key not in _sent_this_run:
            to_send_over25.append(s)
            _sent_this_run.add(key)
    for s in corners_signals:
        key = (s.game.event_id or f"{s.game.home_team}_{s.game.away_team}", "corners")
        if key not in _sent_this_run:
            to_send_corners.append(s)
            _sent_this_run.add(key)

    if to_send_over25 or to_send_corners:
        await send_alerts(
            chat_id=TELEGRAM_CHAT_ID,
            token=TELEGRAM_BOT_TOKEN,
            over25_signals=to_send_over25,
            corners_signals=to_send_corners,
            throttle_seconds=1.0,
        )
        if to_send_over25:
            logger.info("Enviados %d alerta(s) Over 2.5.", len(to_send_over25))
        if to_send_corners:
            logger.info("Enviados %d alerta(s) Escanteios.", len(to_send_corners))
    else:
        logger.debug("Nenhum novo sinal acima do limiar ou já enviado.")


async def main(use_mock: bool = False) -> None:
    """Loop infinito: executa run_cycle a cada SCAN_INTERVAL_SECONDS."""
    global _sent_this_run  # noqa: PLW0603
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning(
            "Configure TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID no .env para receber alertas."
        )

    use_mock_active = USE_MOCK or use_mock
    logger.info(
        "Iniciando robô (intervalo=%ds, use_api=%s, use_mock=%s)",
        SCAN_INTERVAL_SECONDS,
        USE_API,
        use_mock_active,
    )
    cycle_count = 0

    while True:
        try:
            await run_cycle(use_mock=use_mock_active)
            cycle_count += 1
            if cycle_count % _CLEAR_SENT_EVERY_N_CYCLES == 0:
                _sent_this_run.clear()
                logger.debug("Cache de alertas enviados limpo.")
        except asyncio.CancelledError:
            logger.info("Robô cancelado.")
            break
        except Exception as e:
            logger.exception("Erro no ciclo: %s", e)

        await asyncio.sleep(SCAN_INTERVAL_SECONDS)


if __name__ == "__main__":
    use_mock = os.getenv("USE_MOCK", "false").lower() == "true"
    try:
        asyncio.run(main(use_mock=use_mock))
    except KeyboardInterrupt:
        logger.info("Encerrado pelo usuário.")
