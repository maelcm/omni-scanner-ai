# analyzer.py
# Cálculos matemáticos (Poisson) e filtros de entrada para Over 2.5 Gols e Escanteios.

import logging
from dataclasses import dataclass
from typing import Optional

from scanner import LiveGame

logger = logging.getLogger(__name__)

# Importação condicional do scipy para Poisson
try:
    from scipy.stats import poisson
except ImportError:
    poisson = None  # type: ignore


# ---------------------------------------------------------------------------
# Constantes de filtro (espelham config.py; podem ser sobrescritas)
# ---------------------------------------------------------------------------

MIN_MINUTE_OVER25 = 55
MIN_GOALS_FOR_OVER25 = 1
MAX_GOALS_FOR_OVER25 = 2
MIN_SHOTS_ON_TARGET_LAST_10 = 3
MIN_DANGER_INDEX = 5
CORNERS_PER_8_MIN = 1.0
MIN_POSSESSION_FAVORITE = 60
MIN_PROBABILITY_ALERT = 0.35


@dataclass
class Over25Signal:
    """Resultado da análise para Over 2.5 Gols."""

    game: LiveGame
    passed_filter: bool
    probability_over25: float
    minutes_remaining: float
    reason: str = ""


@dataclass
class CornersSignal:
    """Resultado da análise para Escanteios."""

    game: LiveGame
    passed_filter: bool
    probability_next_corner: float
    corners_per_minute: float
    favorite_pressing: bool
    reason: str = ""


# ---------------------------------------------------------------------------
# Probabilidade Poisson
# ---------------------------------------------------------------------------

def poisson_probability(lam: float, k: int) -> float:
    """
    P(X = k) para X ~ Poisson(lambda).
    Fallback manual se scipy não estiver disponível.
    """
    if poisson is not None:
        return float(poisson.pmf(k, lam))
    # Aproximação manual: e^(-lam) * lam^k / k!
    import math
    if lam <= 0:
        return 0.0
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def poisson_cdf_at_least(lam: float, k_min: int, k_max: int = 20) -> float:
    """P(X >= k_min) somando até k_max."""
    if poisson is not None:
        return float(1 - poisson.cdf(k_min - 1, lam))
    import math
    p = 0.0
    for k in range(k_min, k_max + 1):
        p += poisson_probability(lam, k)
    return min(1.0, p)


def probability_over25_remaining(
    current_total_goals: int,
    minute: int,
    goals_lambda_per_min: Optional[float] = None,
) -> float:
    """
    Probabilidade de o jogo terminar com mais de 2.5 gols (>= 3),
    dado o placar atual e o minuto, usando Poisson para os minutos restantes.

    Argumentos:
        current_total_goals: gols já marcados (soma dos dois times).
        minute: minuto atual (1–90+).
        goals_lambda_per_min: taxa de gols por minuto (estimada se None).

    Retorno:
        P(total de gols ao fim >= 3).
    """
    minutes_remaining = max(0, 90 - minute)
    if minutes_remaining <= 0:
        return 1.0 if current_total_goals >= 3 else 0.0

    # Taxa de gols por minuto no resto do jogo (média ~0.027 por min = ~2.5 por 90 min)
    if goals_lambda_per_min is None:
        goals_lambda_per_min = 2.5 / 90.0
    lambda_remaining = goals_lambda_per_min * minutes_remaining

    # Precisamos de pelo menos (3 - current_total_goals) gols no tempo restante
    goals_needed = max(0, 3 - current_total_goals)
    if goals_needed == 0:
        return 1.0
    # P(>= goals_needed) = 1 - P(< goals_needed)
    prob = poisson_cdf_at_least(lambda_remaining, goals_needed)
    return round(prob, 4)


def probability_at_least_one_corner(
    corners_per_minute: float,
    minutes_remaining: float,
) -> float:
    """
    P(>= 1 escanteio nos próximos N minutos) modelando como Poisson.
    """
    if minutes_remaining <= 0 or corners_per_minute <= 0:
        return 0.0
    lam = corners_per_minute * minutes_remaining
    return round(1 - poisson_probability(lam, 0), 4)


# ---------------------------------------------------------------------------
# Filtros de entrada
# ---------------------------------------------------------------------------

def analyze_over25(
    game: LiveGame,
    min_minute: int = MIN_MINUTE_OVER25,
    min_goals: int = MIN_GOALS_FOR_OVER25,
    max_goals: int = MAX_GOALS_FOR_OVER25,
    min_shots_last_10: int = MIN_SHOTS_ON_TARGET_LAST_10,
    min_danger_index: int = MIN_DANGER_INDEX,
) -> Over25Signal:
    """
    Filtro Over 2.5 Gols:
    - Jogo no segundo tempo (min >= 55).
    - Placar somado entre 1 e 2 gols.
    - Índice de perigo (AP1+AP2) elevado.
    - Pelo menos 3 chutes no alvo nos últimos 10 minutos.
    """
    minutes_remaining = max(0, 90 - game.minute)
    prob = probability_over25_remaining(game.total_goals, game.minute)
    reasons = []

    if game.minute < min_minute:
        reasons.append(f"minuto {game.minute} < {min_minute}")
    if game.total_goals < min_goals or game.total_goals > max_goals:
        reasons.append(f"placar {game.total_goals} fora do intervalo [{min_goals},{max_goals}]")
    if game.danger_index < min_danger_index:
        reasons.append(f"índice de perigo {game.danger_index} < {min_danger_index}")
    if game.shots_last_10_min_total < min_shots_last_10:
        reasons.append(f"chutes ao alvo (últ. 10 min) {game.shots_last_10_min_total} < {min_shots_last_10}")

    passed = len(reasons) == 0
    return Over25Signal(
        game=game,
        passed_filter=passed,
        probability_over25=prob,
        minutes_remaining=minutes_remaining,
        reason="; ".join(reasons) if reasons else "OK",
    )


def analyze_corners(
    game: LiveGame,
    corners_per_8_min: float = CORNERS_PER_8_MIN,
    min_possession_favorite: float = MIN_POSSESSION_FAVORITE,
) -> CornersSignal:
    """
    Filtro Escanteios:
    - Média de pelo menos 1 canto a cada 8 minutos (até o minuto atual).
    - Time “favorito” (maior posse) perdendo ou empatando e pressionando:
      posse no terço final > 60%.
    """
    if game.minute <= 0:
        return CornersSignal(
            game=game,
            passed_filter=False,
            probability_next_corner=0.0,
            corners_per_minute=0.0,
            favorite_pressing=False,
            reason="minuto inválido",
        )

    total_corners = game.total_corners
    corners_per_minute = total_corners / game.minute
    # Média de 1 a cada 8 min => 1/8 por minuto
    min_corners_per_min = corners_per_8_min / 8.0
    corners_ok = corners_per_minute >= min_corners_per_min

    # Favorito = maior posse; “pressionando” = posse no terço final > 60%
    pos_final_home = game.possession_final_third_home or game.possession_home
    pos_final_away = game.possession_final_third_away or game.possession_away
    favorite_home = game.possession_home >= game.possession_away
    favorite_possession_final = pos_final_home if favorite_home else pos_final_away
    favorite_pressing = favorite_possession_final >= min_possession_favorite

    # Perdendo ou empatando: favorito não está ganhando por mais de 1 gol
    if favorite_home:
        fav_goals, opp_goals = game.home_goals, game.away_goals
    else:
        fav_goals, opp_goals = game.away_goals, game.home_goals
    not_winning_big = fav_goals <= opp_goals + 1
    losing_or_drawing = fav_goals <= opp_goals

    minutes_remaining = max(0, 90 - game.minute)
    prob_corner = probability_at_least_one_corner(corners_per_minute, min(minutes_remaining, 15))

    reasons = []
    if not corners_ok:
        reasons.append(f"média de cantos {corners_per_minute:.2f}/min < 1/8")
    if not favorite_pressing:
        reasons.append(f"posse terço final favorito {favorite_possession_final:.0f}% < {min_possession_favorite}%")
    if not (losing_or_drawing or not_winning_big):
        reasons.append("favorito já ganhando por mais de 1 gol")

    passed = corners_ok and favorite_pressing and (losing_or_drawing or not_winning_big)
    return CornersSignal(
        game=game,
        passed_filter=passed,
        probability_next_corner=prob_corner,
        corners_per_minute=corners_per_minute,
        favorite_pressing=favorite_pressing,
        reason="; ".join(reasons) if reasons else "OK",
    )


def run_analysis(
    games: list[LiveGame],
    min_prob_over25: float = MIN_PROBABILITY_ALERT,
    min_prob_corners: float = MIN_PROBABILITY_ALERT,
) -> tuple[list[Over25Signal], list[CornersSignal]]:
    """
    Executa análise para todos os jogos.
    Retorna listas de sinais que passaram no filtro e têm probabilidade acima do limiar.
    """
    over25_signals: list[Over25Signal] = []
    corners_signals: list[CornersSignal] = []

    for game in games:
        s25 = analyze_over25(game)
        if s25.passed_filter and s25.probability_over25 >= min_prob_over25:
            over25_signals.append(s25)

        sc = analyze_corners(game)
        if sc.passed_filter and sc.probability_next_corner >= min_prob_corners:
            corners_signals.append(sc)

    return over25_signals, corners_signals
