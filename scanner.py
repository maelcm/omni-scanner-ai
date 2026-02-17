# scanner.py
# Módulo de captura de dados ao vivo: Playwright (Bet365) ou API (BetsAPI/Flashscore).
# Prioriza evasão de detecção e uso moderado de memória.

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class LiveGame:
    """Modelo de jogo ao vivo com todas as estatísticas necessárias para os filtros."""

    home_team: str
    away_team: str
    minute: int
    home_goals: int
    away_goals: int
    corners_home: int
    corners_away: int
    shots_on_target_home: int
    shots_on_target_away: int
    possession_home: float  # 0-100
    possession_away: float
    danger_attacks_home: int  # AP1
    danger_attacks_away: int  # AP2
    shots_last_10_min_total: int  # soma dos dois times nos últimos 10 min
    event_url: str = ""
    event_id: str = ""
    # Opcional: terço final (posse no último terço do campo)
    possession_final_third_home: float = 0.0
    possession_final_third_away: float = 0.0

    @property
    def total_goals(self) -> int:
        return self.home_goals + self.away_goals

    @property
    def total_corners(self) -> int:
        return self.corners_home + self.corners_away

    @property
    def total_shots_on_target(self) -> int:
        return self.shots_on_target_home + self.shots_on_target_away

    @property
    def danger_index(self) -> int:
        """Índice de perigo combinado (AP1 + AP2)."""
        return self.danger_attacks_home + self.danger_attacks_away

    def to_dict(self) -> dict:
        return {
            "home_team": self.home_team,
            "away_team": self.away_team,
            "minute": self.minute,
            "home_goals": self.home_goals,
            "away_goals": self.away_goals,
            "corners_home": self.corners_home,
            "corners_away": self.corners_away,
            "shots_on_target_home": self.shots_on_target_home,
            "shots_on_target_away": self.shots_on_target_away,
            "possession_home": self.possession_home,
            "possession_away": self.possession_away,
            "danger_attacks_home": self.danger_attacks_home,
            "danger_attacks_away": self.danger_attacks_away,
            "shots_last_10_min_total": self.shots_last_10_min_total,
            "event_url": self.event_url,
            "event_id": self.event_id,
            "possession_final_third_home": self.possession_final_third_home,
            "possession_final_third_away": self.possession_final_third_away,
        }


# ---------------------------------------------------------------------------
# API (BetsAPI) - alternativa ao scraping; menos risco de bloqueio
# ---------------------------------------------------------------------------

async def fetch_live_games_from_api(api_key: str) -> list[LiveGame]:
    """
    Obtém jogos ao vivo via BetsAPI (ou similar).
    Documentação: https://betsapi.com/docs/
    Retorna lista de LiveGame; em caso de erro, lista vazia.
    """
    import aiohttp

    games: list[LiveGame] = []
    url = "https://api.betsapi.com/v2/events/inplay"
    params = {"token": api_key, "sport_id": "1"}  # 1 = futebol

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=15) as resp:
                if resp.status != 200:
                    logger.warning("BetsAPI status %s", resp.status)
                    return games
                data = await resp.json()
    except Exception as e:
        logger.warning("BetsAPI request failed: %s", e)
        return games

    if not data.get("success") or not data.get("results"):
        return games

    for event in data.get("results", [])[:50]:  # limita para memória
        try:
            gg = event.get("our_event_id") or event.get("id")
            home = event.get("home", {}).get("name", "Home")
            away = event.get("away", {}).get("name", "Away")
            time = event.get("time", "0")
            # time pode ser "45+2" ou "67"
            minute = int("".join(c for c in str(time).split("+")[0] if c.isdigit()) or 0)
            ss = (event.get("ss") or "").strip()
            home_goals, away_goals = 0, 0
            if ss and "-" in ss:
                parts = ss.split("-")
                if len(parts) >= 2:
                    home_goals = int(parts[0].strip()) if parts[0].strip().isdigit() else 0
                    away_goals = int(parts[1].strip()) if parts[1].strip().isdigit() else 0

            # BetsAPI stats (se disponível em endpoint de statistics)
            stats = event.get("stats") or {}
            corners_home = int(stats.get("corners_home") or stats.get("corner_h") or 0)
            corners_away = int(stats.get("corners_away") or stats.get("corner_a") or 0)
            sot_h = int(stats.get("shots_on_target_home") or stats.get("sot_h") or 0)
            sot_a = int(stats.get("shots_on_target_away") or stats.get("sot_a") or 0)
            pos_h = float(stats.get("possession_home") or stats.get("possession_h") or 50)
            pos_a = float(stats.get("possession_away") or stats.get("possession_a") or 50)
            da_h = int(stats.get("danger_attacks_home") or stats.get("da_h") or 0)
            da_a = int(stats.get("danger_attacks_away") or stats.get("da_a") or 0)

            games.append(
                LiveGame(
                    home_team=home,
                    away_team=away,
                    minute=minute,
                    home_goals=home_goals,
                    away_goals=away_goals,
                    corners_home=corners_home,
                    corners_away=corners_away,
                    shots_on_target_home=sot_h,
                    shots_on_target_away=sot_a,
                    possession_home=pos_h,
                    possession_away=pos_a,
                    danger_attacks_home=da_h,
                    danger_attacks_away=da_a,
                    shots_last_10_min_total=int(stats.get("shots_last_10") or 0),
                    event_url=event.get("link") or f"https://www.bet365.com/?event_id={gg}",
                    event_id=str(gg),
                    possession_final_third_home=float(stats.get("possession_final_third_home") or pos_h),
                    possession_final_third_away=float(stats.get("possession_final_third_away") or pos_a),
                )
            )
        except (KeyError, TypeError, ValueError) as e:
            logger.debug("Skip event %s: %s", event.get("id"), e)
            continue

    return games


# ---------------------------------------------------------------------------
# Playwright - scraping Bet365 com evasão de detecção
# ---------------------------------------------------------------------------

async def fetch_live_games_playwright(
    headless: bool = True,
    bet365_url: Optional[str] = None,
) -> list[LiveGame]:
    """
    Usa Playwright para capturar jogos ao vivo na Bet365.
    Medidas de evasão: viewport real, user-agent, sem automation flags, delays.
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        logger.warning("Playwright não instalado. Execute: playwright install chromium")
        return []

    from config import BET365_LIVE_URL, HEADLESS

    url = bet365_url or BET365_LIVE_URL
    headless = headless if bet365_url is None else HEADLESS
    games: list[LiveGame] = []

    async with async_playwright() as p:
        # Chromium com argumentos que reduzem detecção
        browser = await p.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-accelerated-2d-canvas",
                "--disable-gpu",
                "--window-size=1920,1080",
            ],
        )

        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            java_script_enabled=True,
            bypass_csp=True,
            ignore_https_errors=True,
        )
        await context.add_init_script(
            """
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.chrome = { runtime: {} };
        """
        )

        page = await context.new_page()
        await page.set_extra_http_headers({"Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"})

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            await asyncio.sleep(2 + (1 if headless else 0))  # estabilização

            # Extração em lote via JS (menos tráfego Python↔browser, mais eficiente)
            games = await _extract_games_via_js(page)
            games = [g for g in games if g.minute >= 1]

            if not games:
                logger.info(
                    "Nenhum jogo extraído do DOM. Ajuste os seletores em scanner.py ou use USE_API=true."
                )

        except Exception as e:
            logger.warning("Playwright navigation/parsing failed: %s", e)
        finally:
            await context.close()
            await browser.close()

    return games


async def _extract_games_via_js(page) -> list[LiveGame]:
    """
    Extrai jogos via evaluate no browser (evita muitas chamadas Python↔browser).
    A Bet365 usa estrutura dinâmica; este JS é genérico e deve ser ajustado ao DOM real.
    """
    raw = await page.evaluate(
        """
        () => {
            const games = [];
            const containers = document.querySelectorAll('[class*="ovm-Fixture"], [class*="gl-Market"], [data-testid*="event"]');
            containers.forEach(c => {
                const text = c.innerText || '';
                const parts = text.split(/\\s*\\d+\\s*-\\s*\\d+\\s*|\\s*\\d+\\'\\s*/);
                const scoreMatch = text.match(/(\\d+)\\s*-\\s*(\\d+)/);
                const minMatch = text.match(/(\\d+)\\s*[\'\']/);
                const home = (parts[0] || '').trim().slice(0, 40);
                const away = (parts[1] || '').trim().slice(0, 40);
                if (!home || !away) return;
                games.push({
                    home_team: home,
                    away_team: away,
                    home_goals: scoreMatch ? parseInt(scoreMatch[1], 10) : 0,
                    away_goals: scoreMatch ? parseInt(scoreMatch[2], 10) : 0,
                    minute: minMatch ? parseInt(minMatch[1], 10) : 0,
                    event_id: c.getAttribute('data-event-id') || c.getAttribute('data-id') || ''
                });
            });
            return games;
        }
    """
    )
    out: list[LiveGame] = []
    for r in raw or []:
        try:
            out.append(
                LiveGame(
                    home_team=r.get("home_team", "Home"),
                    away_team=r.get("away_team", "Away"),
                    minute=int(r.get("minute", 0)),
                    home_goals=int(r.get("home_goals", 0)),
                    away_goals=int(r.get("away_goals", 0)),
                    corners_home=0,
                    corners_away=0,
                    shots_on_target_home=0,
                    shots_on_target_away=0,
                    possession_home=50.0,
                    possession_away=50.0,
                    danger_attacks_home=0,
                    danger_attacks_away=0,
                    shots_last_10_min_total=0,
                    event_url=r.get("event_id") and f"https://www.bet365.com/?event_id={r['event_id']}" or "",
                    event_id=str(r.get("event_id", "")),
                )
            )
        except (TypeError, ValueError):
            continue
    return out


# ---------------------------------------------------------------------------
# Ponto único de entrada: escolhe API ou Playwright
# ---------------------------------------------------------------------------

def get_mock_live_games() -> list[LiveGame]:
    """Retorna jogos mock para desenvolvimento/testes sem API nem Bet365."""
    return [
        LiveGame(
            home_team="Time A",
            away_team="Time B",
            minute=58,
            home_goals=1,
            away_goals=0,
            corners_home=5,
            corners_away=3,
            shots_on_target_home=4,
            shots_on_target_away=2,
            possession_home=65.0,
            possession_away=35.0,
            danger_attacks_home=12,
            danger_attacks_away=5,
            shots_last_10_min_total=4,
            event_url="https://www.bet365.com/",
            event_id="mock1",
            possession_final_third_home=68.0,
            possession_final_third_away=32.0,
        ),
        LiveGame(
            home_team="Time C",
            away_team="Time D",
            minute=62,
            home_goals=1,
            away_goals=1,
            corners_home=7,
            corners_away=4,
            shots_on_target_home=3,
            shots_on_target_away=3,
            possession_home=58.0,
            possession_away=42.0,
            danger_attacks_home=8,
            danger_attacks_away=7,
            shots_last_10_min_total=5,
            event_url="https://www.bet365.com/",
            event_id="mock2",
            possession_final_third_home=62.0,
            possession_final_third_away=38.0,
        ),
    ]


async def get_live_games(
    use_api: bool = False,
    api_key: str = "",
    use_mock: bool = False,
) -> list[LiveGame]:
    """
    Retorna lista de jogos ao vivo.
    use_mock=True -> dados mock (testes).
    use_api=True e api_key preenchida -> BetsAPI.
    Caso contrário -> Playwright (Bet365).
    """
    if use_mock:
        return get_mock_live_games()
    if use_api and api_key:
        return await fetch_live_games_from_api(api_key)
    return await fetch_live_games_playwright()
