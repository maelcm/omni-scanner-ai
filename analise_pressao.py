# analise_pressao.py - OMNI-SCANNER AI
# Análise de Pressão com base em fixtures/statistics (Attacks, Dangerous Attacks, Shots on Goal, Corners).
# APM = Ataques Perigosos por Minuto = Dangerous Attacks / Minuto_Atual.

from dataclasses import dataclass
from typing import List

from scanner_apisports import LiveGame


@dataclass
class AlertaOver25Quente:
    """Condição Ouro: jogo muito quente para Over 2.5 gols."""
    game: LiveGame
    apm: float
    shots_on_goal: int
    score_sum: int


@dataclass
class AlertaEscanteioZoiao:
    """Condição Ouro: oportunidade de escanteio limite (zoião)."""
    game: LiveGame
    minute: int
    favorite_losing: bool
    dangerous_attacks_last_5_min: float


def _favorito_perdendo(game: LiveGame) -> bool:
    """Favorito = maior posse. Perdendo = tem menos gols que o adversário."""
    if game.possession_home >= game.possession_away:
        return game.home_goals < game.away_goals
    return game.away_goals < game.home_goals


def Analise_de_Pressao(games: List[LiveGame]) -> tuple[List[AlertaOver25Quente], List[AlertaEscanteioZoiao]]:
    """
    Analisa pressão com dados de fixtures/statistics (Attacks, Dangerous Attacks, Shots on Goal, Corners).
    APM = Dangerous Attacks / Minuto_Atual.

    Condição Ouro 1 (Over 2.5 quente):
        (APM > 1.2) AND (Shots on Goal > 3) AND (Score_Sum <= 2)
        → Enviar "🔥 JOGO MUITO QUENTE PARA OVER 2.5 GOLS"

    Condição Ouro 2 (Escanteio Zoião):
        (Minute > 80) AND (Favorite_Losing == True) AND (Dangerous_Attacks_Last_5_Min > 5)
        → Enviar "🚩 OPORTUNIDADE DE ESCANTEIO LIMITE (ZOIÃO)"
    """
    alertas_over25_quente: List[AlertaOver25Quente] = []
    alertas_zoiao: List[AlertaEscanteioZoiao] = []

    for g in games:
        apm = g.ap_per_minute
        shots_on_goal = g.total_shots_on_goal
        score_sum = g.total_goals

        # Condição Ouro 1: Over 2.5 quente
        if apm > 1.2 and shots_on_goal > 3 and score_sum <= 2:
            alertas_over25_quente.append(
                AlertaOver25Quente(
                    game=g,
                    apm=apm,
                    shots_on_goal=shots_on_goal,
                    score_sum=score_sum,
                )
            )

        # Condição Ouro 2: Escanteio Zoião (estimativa: DA últimos 5 min)
        da_last_5 = g.dangerous_attacks_last_5_min_estimate
        favorite_losing = _favorito_perdendo(g)
        if g.minute > 80 and favorite_losing and da_last_5 > 5:
            alertas_zoiao.append(
                AlertaEscanteioZoiao(
                    game=g,
                    minute=g.minute,
                    favorite_losing=favorite_losing,
                    dangerous_attacks_last_5_min=da_last_5,
                )
            )

    return alertas_over25_quente, alertas_zoiao
