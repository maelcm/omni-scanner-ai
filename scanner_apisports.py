# scanner_apisports.py - OMNI-SCANNER AI
# Coleta de jogos ao vivo via API-Sports (fixtures?live=all + fixtures/statistics).

import logging
import time
from dataclasses import dataclass
from typing import Any, Optional

import requests

from config import API_KEY

logger = logging.getLogger(__name__)

BASE_URL = "https://v3.football.api-sports.io"
HEADERS = {"x-apisports-key": API_KEY} if API_KEY else {}


@dataclass
class LiveGame:
    """Jogo ao vivo com estatísticas para os filtros OMNI-SCANNER."""

    fixture_id: int
    home_team: str
    away_team: str
    minute: int
    home_goals: int
    away_goals: int
    corners_home: int
    corners_away: int
    shots_on_goal_home: int
    shots_on_goal_away: int
    dangerous_attacks_home: int
    dangerous_attacks_away: int
    possession_home: float
    possession_away: float
    # Estimativa: chutes no gol nos últimos 10 min (proporção do total pelo tempo)
    shots_last_10_min: float
    attacks_home: int = 0
    attacks_away: int = 0

    @property
    def total_goals(self) -> int:
        return self.home_goals + self.away_goals

    @property
    def total_corners(self) -> int:
        return self.corners_home + self.corners_away

    @property
    def total_shots_on_goal(self) -> int:
        return self.shots_on_goal_home + self.shots_on_goal_away

    @property
    def total_dangerous_attacks(self) -> int:
        return self.dangerous_attacks_home + self.dangerous_attacks_away

    @property
    def total_attacks(self) -> int:
        return self.attacks_home + self.attacks_away

    @property
    def ap_per_minute(self) -> float:
        """APM = Ataques Perigosos por Minuto (Dangerous Attacks / Minuto_Atual)."""
        if self.minute <= 0:
            return 0.0
        return self.total_dangerous_attacks / self.minute

    @property
    def dangerous_attacks_last_5_min_estimate(self) -> float:
        """Estimativa de Ataques Perigosos nos últimos 5 min: (Total DA / minuto) * 5."""
        if self.minute <= 0:
            return 0.0
        return (self.total_dangerous_attacks / self.minute) * 5.0


# Controle de log quando limite diário é atingido (evitar spam a cada ciclo)
_last_daily_limit_log: float = 0.0
_DAILY_LIMIT_LOG_INTERVAL_SEC = 1800  # 30 min

def _is_daily_limit_error(errors: dict) -> bool:
    """Verifica se a resposta indica limite diário de requisições."""
    if not errors:
        return False
    for v in (errors.values() if isinstance(errors, dict) else []):
        s = (v if isinstance(v, str) else str(v)).lower()
        if "request limit" in s or "limit for the day" in s or "limit for today" in s:
            return True
    return False


def _get(path: str, params: Optional[dict] = None) -> tuple[Optional[dict], bool]:
    """
    GET na API-Sports. Retorna (data, daily_limit_hit).
    daily_limit_hit=True quando o limite diário foi atingido.
    """
    global _last_daily_limit_log
    url = f"{BASE_URL}{path}"
    try:
        r = requests.get(url, headers=HEADERS, params=params or {}, timeout=15)
        if r.status_code == 429:
            logger.warning("API-Sports: limite de cota (429). Aguarde.")
            return None, False
        if r.status_code != 200:
            logger.warning("API-Sports %s: %s", r.status_code, r.text[:200])
            return None, False
        data = r.json()
        errors = data.get("errors") or {}
        if errors:
            daily_limit = _is_daily_limit_error(errors)
            if daily_limit:
                now = time.time()
                if now - _last_daily_limit_log >= _DAILY_LIMIT_LOG_INTERVAL_SEC:
                    logger.warning(
                        "API-Sports: limite diário de requisições atingido. "
                        "Próxima tentativa em 30 min. Erro: %s", errors
                    )
                    _last_daily_limit_log = now
            else:
                logger.warning("API-Sports errors: %s", errors)
            return None, daily_limit
        return data, False
    except requests.RequestException as e:
        logger.warning("API-Sports request failed: %s", e)
        return None, False


def _parse_stat(statistics: list[dict], *type_names: str) -> int:
    """Retorna o valor da primeira estatística cujo type bate com um dos nomes."""
    for s in statistics:
        t = (s.get("type") or "").strip().lower()
        v = s.get("value")
        if t in (n.lower() for n in type_names) and v is not None:
            try:
                return int(v) if isinstance(v, (int, float)) else int(str(v).replace("%", ""))
            except (ValueError, TypeError):
                pass
    return 0


def _parse_possession(statistics: list[dict]) -> float:
    for s in statistics:
        t = (s.get("type") or "").strip().lower()
        if "possession" in t or "posse" in t:
            try:
                v = s.get("value")
                if v is None:
                    continue
                return float(v) if isinstance(v, (int, float)) else float(str(v).replace("%", "").replace(",", "."))
            except (ValueError, TypeError):
                pass
    return 50.0


def fetch_live_fixtures() -> tuple[list[dict], bool]:
    """Lista jogos ao vivo: GET fixtures?live=all. Retorna (lista, daily_limit_hit)."""
    data, daily_limit = _get("/fixtures", params={"live": "all"})
    if not data or "response" not in data:
        return [], daily_limit
    return data.get("response", []), daily_limit


def fetch_fixture_statistics(fixture_id: int) -> tuple[Optional[list[dict]], bool]:
    """Estatísticas do jogo. Retorna (dados ou None, daily_limit_hit)."""
    data, daily_limit = _get("/fixtures/statistics", params={"fixture": fixture_id})
    if not data or "response" not in data:
        return None, daily_limit
    return data.get("response", []), daily_limit


def build_live_game(raw: dict, statistics: Optional[list[dict]] = None) -> Optional[LiveGame]:
    """Monta um LiveGame a partir da resposta do fixture e (opcional) statistics."""
    fixture = raw.get("fixture") or {}
    status = fixture.get("status") or {}
    minute = int(status.get("elapsed") or 0)
    teams = raw.get("teams") or {}
    goals = raw.get("goals") or {}
    home_name = (teams.get("home") or {}).get("name") or "Home"
    away_name = (teams.get("away") or {}).get("name") or "Away"
    home_goals = int(goals.get("home") or 0)
    away_goals = int(goals.get("away") or 0)
    fixture_id = int(fixture.get("id") or 0)

    if not statistics or len(statistics) < 2:
        return LiveGame(
            fixture_id=fixture_id,
            home_team=home_name,
            away_team=away_name,
            minute=minute,
            home_goals=home_goals,
            away_goals=away_goals,
            corners_home=0,
            corners_away=0,
            shots_on_goal_home=0,
            shots_on_goal_away=0,
            dangerous_attacks_home=0,
            dangerous_attacks_away=0,
            possession_home=50.0,
            possession_away=50.0,
            shots_last_10_min=0.0,
            attacks_home=0,
            attacks_away=0,
        )

    home_stats = statistics[0].get("statistics") or []
    away_stats = statistics[1].get("statistics") or []

    corners_h = _parse_stat(home_stats, "Corner Kicks", "Corner Kicks Won", "Total Corners", "Corners")
    corners_a = _parse_stat(away_stats, "Corner Kicks", "Corner Kicks Won", "Total Corners", "Corners")
    shots_h = _parse_stat(home_stats, "Shots on Goal", "Shots on Target", "Shots on Goal")
    shots_a = _parse_stat(away_stats, "Shots on Goal", "Shots on Target", "Shots on Goal")
    da_h = _parse_stat(home_stats, "Dangerous Attacks", "Dangerous Attack", "Dangerous Attacks")
    da_a = _parse_stat(away_stats, "Dangerous Attacks", "Dangerous Attack", "Dangerous Attacks")
    att_h = _parse_stat(home_stats, "Attacks", "Total attacks", "Attacks")
    att_a = _parse_stat(away_stats, "Attacks", "Total attacks", "Attacks")
    pos_h = _parse_possession(home_stats)
    pos_a = _parse_possession(away_stats)
    if pos_h + pos_a > 0:
        total = pos_h + pos_a
        pos_h = 100.0 * pos_h / total
        pos_a = 100.0 * pos_a / total
    else:
        pos_h, pos_a = 50.0, 50.0

    total_shots = shots_h + shots_a
    if minute > 0 and total_shots > 0:
        shots_last_10 = (total_shots / minute) * 10.0
    else:
        shots_last_10 = 0.0

    return LiveGame(
        fixture_id=fixture_id,
        home_team=home_name,
        away_team=away_name,
        minute=minute,
        home_goals=home_goals,
        away_goals=away_goals,
        corners_home=corners_h,
        corners_away=corners_a,
        shots_on_goal_home=shots_h,
        shots_on_goal_away=shots_a,
        dangerous_attacks_home=da_h,
        dangerous_attacks_away=da_a,
        possession_home=pos_h,
        possession_away=pos_a,
        shots_last_10_min=shots_last_10,
        attacks_home=att_h,
        attacks_away=att_a,
    )


# Limite da API-Sports: 10 requisições por minuto (plano gratuito).
# 1 = fixtures?live=all, resto = statistics por jogo.
MAX_STATISTICS_PER_CYCLE = 9
DELAY_BETWEEN_STATISTICS_SEC = 6


def get_live_games() -> tuple[list[LiveGame], bool]:
    """
    Obtém jogos ao vivo e consulta statistics para no máximo 9 jogos por ciclo.
    Retorna (lista de jogos, daily_limit_hit).
    Quando daily_limit_hit=True, o robô deve aguardar mais tempo antes de tentar de novo.
    """
    try:
        if not API_KEY:
            logger.warning("API_KEY não configurada no .env")
            return [], False

        raw_list, daily_limit = fetch_live_fixtures()
        if daily_limit:
            return [], True
        if not raw_list:
            return [], False

        games: list[LiveGame] = []
        for i, raw in enumerate(raw_list[:MAX_STATISTICS_PER_CYCLE]):
            fid = (raw.get("fixture") or {}).get("id")
            if not fid:
                continue
            if i > 0:
                time.sleep(DELAY_BETWEEN_STATISTICS_SEC)
            stats, daily_limit = fetch_fixture_statistics(fid)
            if daily_limit:
                return games, True
            g = build_live_game(raw, stats)
            if g and g.minute >= 1:
                games.append(g)
        return games, False
    except requests.RequestException as e:
        logger.warning("Erro de conexão na coleta (API oscilou): %s", e)
        return [], False
    except (KeyError, TypeError, ValueError) as e:
        logger.warning("Erro ao processar resposta da API: %s", e)
        return [], False
