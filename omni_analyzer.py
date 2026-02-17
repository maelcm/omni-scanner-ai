# omni_analyzer.py - OMNI-SCANNER AI
# Filtros Over 2.5 Gols e Cantos conforme especificação.

from dataclasses import dataclass
from typing import List

from config import (
    CORNERS_MAX_MINUTE,
    CORNERS_MIN_MINUTE,
    CORNERS_MIN_PER_7_MIN,
    OVER25_MAX_GOALS,
    OVER25_MAX_MINUTE,
    OVER25_MIN_AP_PER_MINUTE,
    OVER25_MIN_SHOTS_LAST_10,
    OVER25_MIN_MINUTE,
)
from scanner_apisports import LiveGame


@dataclass
class Over25Signal:
    game: LiveGame
    passed: bool
    ap_per_min: float
    tipo_entrada: str = "Over 2.5 Gols"
    reasons: List[str] = None  # motivos de não passar (debug)

    def __post_init__(self):
        if self.reasons is None:
            self.reasons = []


@dataclass
class CornersSignal:
    game: LiveGame
    passed: bool
    corners_per_7_min: float
    tipo_entrada: str = "Escanteios"
    reasons: List[str] = None  # motivos de não passar (debug)

    def __post_init__(self):
        if self.reasons is None:
            self.reasons = []


def _favorito_perdendo_ou_empatando(game: LiveGame) -> bool:
    """Favorito = maior posse. Perdendo ou empatando = não está ganhando por mais de 1 gol."""
    if game.possession_home >= game.possession_away:
        return game.home_goals <= game.away_goals + 1
    return game.away_goals <= game.home_goals + 1


def filter_over25(game: LiveGame) -> Over25Signal:
    """
    FILTRO GOL (Over 2.5):
    - Minuto: entre 50' e 75'.
    - Placar: soma de gols <= 2.
    - Pressão: (Ataques Perigosos / Minuto) > 1.1 E (Chutes no Gol nos últimos 10min) >= 2.
    """
    reasons: List[str] = []
    ok_minute = OVER25_MIN_MINUTE <= game.minute <= OVER25_MAX_MINUTE
    if not ok_minute:
        reasons.append(f"minuto {game.minute}' fora da faixa 50-75")
    ok_goals = game.total_goals <= OVER25_MAX_GOALS
    if not ok_goals:
        reasons.append(f"placar {game.total_goals} > {OVER25_MAX_GOALS}")
    ap_per_min = game.ap_per_minute
    ok_ap = ap_per_min > OVER25_MIN_AP_PER_MINUTE
    if not ok_ap:
        reasons.append(f"AP/min {ap_per_min:.1f} <= {OVER25_MIN_AP_PER_MINUTE}")
    ok_shots = game.shots_last_10_min >= OVER25_MIN_SHOTS_LAST_10
    if not ok_shots:
        reasons.append(f"chutes últ 10min {game.shots_last_10_min:.1f} < {OVER25_MIN_SHOTS_LAST_10}")
    passed = ok_minute and ok_goals and ok_ap and ok_shots
    return Over25Signal(
        game=game,
        passed=passed,
        ap_per_min=ap_per_min,
        tipo_entrada="Over 2.5 Gols",
        reasons=reasons,
    )


def filter_corners(game: LiveGame) -> CornersSignal:
    """
    FILTRO CANTOS (Escanteios):
    - Minuto: 80' a 90'.
    - Situação: Favorito perdendo ou empatando.
    - Estatística: Média de 1 escanteio a cada 7 minutos de jogo.
    """
    reasons: List[str] = []
    ok_minute = CORNERS_MIN_MINUTE <= game.minute <= CORNERS_MAX_MINUTE
    if not ok_minute:
        reasons.append(f"minuto {game.minute}' fora da faixa 80-90")
    ok_situacao = _favorito_perdendo_ou_empatando(game)
    if not ok_situacao:
        reasons.append("favorito não está perdendo/empatando")
    if game.minute <= 0:
        corners_per_7 = 0.0
    else:
        corners_per_7 = (game.total_corners / game.minute) * 7.0
    ok_media = corners_per_7 >= CORNERS_MIN_PER_7_MIN
    if not ok_media:
        reasons.append(f"média cantos/7min {corners_per_7:.2f} < {CORNERS_MIN_PER_7_MIN}")
    passed = ok_minute and ok_situacao and ok_media
    return CornersSignal(
        game=game,
        passed=passed,
        corners_per_7_min=corners_per_7,
        tipo_entrada="Escanteios",
        reasons=reasons,
    )


def run_filters(games: List[LiveGame]) -> tuple[List[Over25Signal], List[CornersSignal], List[tuple[Over25Signal, CornersSignal]]]:
    """Aplica filtros a todos os jogos. Retorna (sinais Over 2.5, sinais Cantos, todos para debug)."""
    over25_list: List[Over25Signal] = []
    corners_list: List[CornersSignal] = []
    all_signals: List[tuple[Over25Signal, CornersSignal]] = []
    for g in games:
        s25 = filter_over25(g)
        sc = filter_corners(g)
        all_signals.append((s25, sc))
        if s25.passed:
            over25_list.append(s25)
        if sc.passed:
            corners_list.append(sc)
    return over25_list, corners_list, all_signals
