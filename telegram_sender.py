# telegram_sender.py
# Envio de alertas formatados via python-telegram-bot (async).

import asyncio
import logging

from analyzer import CornersSignal, Over25Signal

logger = logging.getLogger(__name__)

def _format_message_over25(signal: Over25Signal) -> str:
    """Formata mensagem de alerta para Over 2.5 Gols."""
    g = signal.game
    lines = [
        "⚽ *OVER 2.5 GOLS*",
        "",
        f"🏟 *{g.home_team}* vs *{g.away_team}*",
        f"📊 Placar: {g.home_goals}-{g.away_goals}  |  ⏱ {g.minute}'",
        "",
        "📈 Estatísticas:",
        f"  • Chutes ao alvo (últ. 10 min): {g.shots_last_10_min_total}",
        f"  • Índice de perigo (AP): {g.danger_index}",
        f"  • Posse: {g.possession_home:.0f}% - {g.possession_away:.0f}%",
        "",
        f"🎲 P(Over 2.5 nos {signal.minutes_remaining:.0f} min restantes): *{signal.probability_over25:.1%}*",
    ]
    if g.event_url:
        lines.append(f"\n🔗 [Abrir evento]({g.event_url})")
    return "\n".join(lines)


def _format_message_corners(signal: CornersSignal) -> str:
    """Formata mensagem de alerta para Escanteios."""
    g = signal.game
    lines = [
        "🔄 *ESCANTEIOS*",
        "",
        f"🏟 *{g.home_team}* vs *{g.away_team}*",
        f"📊 Placar: {g.home_goals}-{g.away_goals}  |  ⏱ {g.minute}'",
        f"📐 Cantos: {g.corners_home}-{g.corners_away} (total {g.total_corners})",
        "",
        "📈 Estatísticas:",
        f"  • Média: {signal.corners_per_minute:.2f} cantos/min",
        f"  • Favorito pressionando (terço final): {'Sim' if signal.favorite_pressing else 'Não'}",
        f"  • Posse: {g.possession_home:.0f}% - {g.possession_away:.0f}%",
        "",
        f"🎲 P(próximo canto em até 15 min): *{signal.probability_next_corner:.1%}*",
    ]
    if g.event_url:
        lines.append(f"\n🔗 [Abrir evento]({g.event_url})")
    return "\n".join(lines)


async def init_bot(token: str) -> bool:
    """Valida o token do Telegram. Retorna True se o token for válido."""
    try:
        from telegram import Bot

        bot = Bot(token=token)
        me = await bot.get_me()
        logger.info("Telegram bot conectado: @%s", me.username)
        return True
    except Exception as e:
        logger.warning("Falha ao conectar Telegram: %s", e)
        return False


async def send_alert_over25(
    chat_id: str,
    signal: Over25Signal,
    token: str,
) -> bool:
    """Envia alerta de Over 2.5 para o chat_id."""
    try:
        from telegram import Bot
        from telegram.constants import ParseMode

        bot = Bot(token=token)
        text = _format_message_over25(signal)
        await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=ParseMode.MARKDOWN,
            disable_web_page_preview=True,
        )
        return True
    except Exception as e:
        logger.warning("Falha ao enviar alerta Over 2.5: %s", e)
        return False


async def send_alert_corners(
    chat_id: str,
    signal: CornersSignal,
    token: str,
) -> bool:
    """Envia alerta de Escanteios para o chat_id."""
    try:
        from telegram import Bot
        from telegram.constants import ParseMode

        bot = Bot(token=token)
        text = _format_message_corners(signal)
        await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=ParseMode.MARKDOWN,
            disable_web_page_preview=True,
        )
        return True
    except Exception as e:
        logger.warning("Falha ao enviar alerta Escanteios: %s", e)
        return False


async def send_alerts(
    chat_id: str,
    token: str,
    over25_signals: list[Over25Signal],
    corners_signals: list[CornersSignal],
    throttle_seconds: float = 1.0,
) -> None:
    """
    Envia todos os alertas (Over 2.5 e Escanteios) com intervalo para evitar rate limit.
    """
    if not token or not chat_id:
        logger.warning("TELEGRAM_CHAT_ID ou TELEGRAM_BOT_TOKEN não configurados.")
        return

    for s in over25_signals:
        await send_alert_over25(chat_id, s, token)
        await asyncio.sleep(throttle_seconds)

    for s in corners_signals:
        await send_alert_corners(chat_id, s, token)
        await asyncio.sleep(throttle_seconds)
