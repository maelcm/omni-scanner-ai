# Teste rápido: importações e análise (sem Telegram)
from scanner import get_mock_live_games
from analyzer import run_analysis

games = get_mock_live_games()
print("Jogos mock:", len(games))
for g in games:
    print(" -", g.home_team, "vs", g.away_team, "|", g.minute, "'", "|", g.home_goals, "-", g.away_goals)

o25, cor = run_analysis(games)
print("Sinais Over 2.5:", len(o25))
print("Sinais Escanteios:", len(cor))
for s in o25:
    print("  Over2.5:", s.game.home_team, "vs", s.game.away_team, "P=", s.probability_over25)
for s in cor:
    print("  Corners:", s.game.home_team, "vs", s.game.away_team, "P=", s.probability_next_corner)
print("OK")
