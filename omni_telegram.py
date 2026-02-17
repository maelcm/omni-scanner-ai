# omni_telegram.py - OMNI-SCANNER AI
# Envio de alertas no formato especificado.

import logging
from typing import List

import requests

from config import BET365_VER_ODD, TELEGRAM_CHAT_ID, TELEGRAM_TOKEN
from omni_analyzer import CornersSignal, Over25Signal
from analise_pressao import AlertaEscanteioZoiao, AlertaOver25Quente

logger = logging.getLogger(__name__)

TELEGRAM_SEND_URL = "https://api.telegram.org/bot{token}/sendMessage"


def _format_alert(home: str, away: str, minute: int, score: str, apm: float, tipo_entrada: str) -> str:
    """Formato do alerta conforme especificação."""
    return (
        "🚨 **ALERTA OMNI-SCANNER** 🚨\n"
        f"⚽ Jogo: {home} vs {away}\n"
        f"⏱️ Tempo: {minute}' | 📊 Placar: {score}\n"
        f"🔥 Pressão: {apm:.1f} AP/min\n"
        f"🎯 ENTRADA SUGERIDA: {tipo_entrada}\n"
        f"📈 Odd Atual: {BET365_VER_ODD}"
    )


def send_over25(signal: Over25Signal) -> bool:
    g = signal.game
    score = f"{g.home_goals}-{g.away_goals}"
    text = _format_alert(
        g.home_team, g.away_team, g.minute, score,
        signal.ap_per_min, signal.tipo_entrada,
    )
    return _send_telegram(text)


def send_corners(signal: CornersSignal) -> bool:
    g = signal.game
    score = f"{g.home_goals}-{g.away_goals}"
    # Usamos AP/min como “pressão” no texto (cantos/min equivalente)
    apm = g.ap_per_minute
    text = _format_alert(
        g.home_team, g.away_team, g.minute, score,
        apm, signal.tipo_entrada,
    )
    return _send_telegram(text)


def _send_telegram(text: str) -> bool:
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("TELEGRAM_TOKEN ou TELEGRAM_CHAT_ID não configurados.")
        return False
    url = TELEGRAM_SEND_URL.format(token=TELEGRAM_TOKEN)
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
    }
    try:
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code != 200:
            logger.warning("Telegram send failed: %s %s", r.status_code, r.text[:200])
            return False
        return True
    except requests.RequestException as e:
        logger.warning("Telegram request failed: %s", e)
        return False


def send_pressao_over25_quente(alerta: AlertaOver25Quente) -> bool:
    """Envia: 🔥 JOGO MUITO QUENTE PARA OVER 2.5 GOLS"""
    g = alerta.game
    text = (
        "🔥 **JOGO MUITO QUENTE PARA OVER 2.5 GOLS** 🔥\n\n"
        f"⚽ {g.home_team} vs {g.away_team}\n"
        f"⏱️ {g.minute}' | Placar: {g.home_goals}-{g.away_goals}\n"
        f"📊 APM: {alerta.apm:.1f} | Chutes no Gol: {alerta.shots_on_goal}\n"
        f"📈 Odd: {BET365_VER_ODD}"
    )
    return _send_telegram(text)


def send_pressao_escanteio_zoiao(alerta: AlertaEscanteioZoiao) -> bool:
    """Envia: 🚩 OPORTUNIDADE DE ESCANTEIO LIMITE (ZOIÃO)"""
    g = alerta.game
    text = (
        "🚩 **OPORTUNIDADE DE ESCANTEIO LIMITE (ZOIÃO)** 🚩\n\n"
        f"⚽ {g.home_team} vs {g.away_team}\n"
        f"⏱️ {g.minute}' | Placar: {g.home_goals}-{g.away_goals}\n"
        f"🔥 AP últimos 5 min (est.): {alerta.dangerous_attacks_last_5_min:.1f}\n"
        f"📈 Odd: {BET365_VER_ODD}"
    )
    return _send_telegram(text)


def send_alerts(over25_list: List[Over25Signal], corners_list: List[CornersSignal]) -> None:
    """Envia todos os alertas (Over 2.5 e Cantos)."""
    for s in over25_list:
        send_over25(s)
    for s in corners_list:
        send_corners(s)


def send_alertas_pressao(
    over25_quente: List[AlertaOver25Quente],
    zoiao: List[AlertaEscanteioZoiao],
) -> None:
    """Envia alertas da Análise de Pressão (Ouro)."""
    for a in over25_quente:
        send_pressao_over25_quente(a)
    for a in zoiao:
        send_pressao_escanteio_zoiao(a)
