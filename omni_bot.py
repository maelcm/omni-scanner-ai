# omni_bot.py - OMNI-SCANNER AI
# Loop principal: coleta jogos (API-Sports), aplica filtros e envia alertas no Telegram.
# Usa requests e time.sleep(60) para evitar estouro de cota.

import logging
import sys
import time

from config import API_KEY, SCAN_INTERVAL_SECONDS, TELEGRAM_CHAT_ID, TELEGRAM_TOKEN
from analise_pressao import Analise_de_Pressao
from omni_analyzer import run_filters
from omni_telegram import send_alerts, send_alertas_pressao
from scanner_apisports import get_live_games

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("omni_bot")

# Evitar duplicar alertas
_sent_fixture_over25: set = set()
_sent_fixture_corners: set = set()
_sent_fixture_pressao_over25: set = set()
_sent_fixture_pressao_zoiao: set = set()
_CLEAR_EVERY = 10
_cycle = 0


# Quando limite diário da API é atingido, aguardar 30 min antes de tentar de novo
SLEEP_WHEN_DAILY_LIMIT_SEC = 30 * 60


def run_cycle() -> bool:
    """
    Uma verificação: buscar jogos -> filtrar -> Análise de Pressão -> enviar alertas.
    Retorna True se o limite diário da API foi atingido (bot deve dormir mais).
    """
    global _cycle, _sent_fixture_over25, _sent_fixture_corners
    global _sent_fixture_pressao_over25, _sent_fixture_pressao_zoiao

    try:
        logger.info("--- Verificação OMNI-SCANNER ---")
        if not API_KEY:
            logger.warning("API_KEY não configurada. Configure no .env")
            return False
        if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
            logger.warning("TELEGRAM_TOKEN ou TELEGRAM_CHAT_ID não configurados. Configure no .env")

        games, daily_limit_hit = get_live_games()
        if daily_limit_hit:
            logger.info(
                "Limite diário da API-Sports atingido. Próxima tentativa em %d min.",
                SLEEP_WHEN_DAILY_LIMIT_SEC // 60,
            )
            return True
        logger.info("Jogos ao vivo: %d", len(games))
        if not games:
            return False

        # Filtros OMNI (Over 2.5 e Cantos)
        over25_list, corners_list, all_signals = run_filters(games)
        logger.info("Sinais Over 2.5: %d | Sinais Cantos: %d", len(over25_list), len(corners_list))

        # Análise de Pressão (condições Ouro)
        alertas_over25_quente, alertas_zoiao = Analise_de_Pressao(games)
        if alertas_over25_quente or alertas_zoiao:
            logger.info("Pressão Ouro: Over 2.5 quente=%d | Zoião=%d", len(alertas_over25_quente), len(alertas_zoiao))

        # Debug: por que cada jogo não passou nos filtros
        for s25, sc in all_signals:
            g = s25.game
            linha = f"  {g.home_team} vs {g.away_team} | {g.minute}' | {g.home_goals}-{g.away_goals} | AP/min={g.ap_per_minute:.1f} | chutes_10min={g.shots_last_10_min:.1f}"
            logger.info(linha)
            if not s25.passed and s25.reasons:
                logger.info("    Over 2.5: %s", " | ".join(s25.reasons))
            elif s25.passed:
                logger.info("    Over 2.5: PASSOU")
            if not sc.passed and sc.reasons:
                logger.info("    Cantos:   %s", " | ".join(sc.reasons))
            elif sc.passed:
                logger.info("    Cantos:   PASSOU")

        # Envio: filtros OMNI
        to_send_over25 = [s for s in over25_list if s.game.fixture_id not in _sent_fixture_over25]
        to_send_corners = [s for s in corners_list if s.game.fixture_id not in _sent_fixture_corners]
        if to_send_over25 or to_send_corners:
            send_alerts(to_send_over25, to_send_corners)
            for s in to_send_over25:
                _sent_fixture_over25.add(s.game.fixture_id)
            for s in to_send_corners:
                _sent_fixture_corners.add(s.game.fixture_id)
            if to_send_over25:
                logger.info("Enviados %d alerta(s) Over 2.5", len(to_send_over25))
            if to_send_corners:
                logger.info("Enviados %d alerta(s) Cantos", len(to_send_corners))

        # Envio: Análise de Pressão (Ouro)
        to_send_quente = [a for a in alertas_over25_quente if a.game.fixture_id not in _sent_fixture_pressao_over25]
        to_send_zoiao = [a for a in alertas_zoiao if a.game.fixture_id not in _sent_fixture_pressao_zoiao]
        if to_send_quente or to_send_zoiao:
            send_alertas_pressao(to_send_quente, to_send_zoiao)
            for a in to_send_quente:
                _sent_fixture_pressao_over25.add(a.game.fixture_id)
            for a in to_send_zoiao:
                _sent_fixture_pressao_zoiao.add(a.game.fixture_id)
            if to_send_quente:
                logger.info("Enviados %d alerta(s) JOGO QUENTE OVER 2.5", len(to_send_quente))
            if to_send_zoiao:
                logger.info("Enviados %d alerta(s) ESCANTEIO ZOIÃO", len(to_send_zoiao))

        if not (to_send_over25 or to_send_corners or to_send_quente or to_send_zoiao):
            logger.info("Nenhum novo sinal para enviar")

        _cycle += 1
        if _cycle % _CLEAR_EVERY == 0:
            _sent_fixture_over25.clear()
            _sent_fixture_corners.clear()
            _sent_fixture_pressao_over25.clear()
            _sent_fixture_pressao_zoiao.clear()
            logger.info("Cache de alertas limpo (próximo ciclo pode reenviar)")
        return False

    except Exception as e:
        logger.exception("Erro no ciclo (API/conexão): %s - robô continua.", e)
        return False


def main() -> None:
    logger.info("OMNI-SCANNER AI iniciado (intervalo=%ds)", SCAN_INTERVAL_SECONDS)
    while True:
        try:
            daily_limit = run_cycle()
            if daily_limit:
                logger.info("Aguardando %d min antes de tentar a API novamente...", SLEEP_WHEN_DAILY_LIMIT_SEC // 60)
                time.sleep(SLEEP_WHEN_DAILY_LIMIT_SEC)
            else:
                time.sleep(SCAN_INTERVAL_SECONDS)
        except KeyboardInterrupt:
            logger.info("Encerrado pelo usuário.")
            break
        except Exception as e:
            logger.exception("Erro na verificação: %s - robô continua.", e)
            time.sleep(SCAN_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
