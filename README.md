# Robô de Análise de Futebol Ao Vivo (Over 2.5 & Escanteios)

Sistema em Python para análise ao vivo com foco em **Over 2.5 Gols** e **Escanteios**, com alertas no Telegram.

---

## OMNI-SCANNER AI (API-Sports)

Versão que usa **API-Sports (Football API v3)** para jogos ao vivo e estatísticas.

### Arquivos

| Arquivo | Função |
|---------|--------|
| `omni_bot.py` | Loop principal (requests + `time.sleep(60)`), log no console |
| `scanner_apisports.py` | Coleta: `fixtures?live=all` + `fixtures/statistics` |
| `omni_analyzer.py` | Filtros Over 2.5 (50–75', AP/min > 1.1, chutes ≥ 2) e Cantos (80–90', 1 canto/7 min) |
| `omni_telegram.py` | Alerta no formato ALERTA OMNI-SCANNER com ENTRADA SUGERIDA e Odd Bet365 |

### Credenciais (.env)

- `API_KEY` – Chave da API-Sports (https://api-football.com)
- `TELEGRAM_TOKEN` – Token do @BotFather (ou `TELEGRAM_BOT_TOKEN`)
- `TELEGRAM_CHAT_ID` – ID do chat (pegue com @userinfobot)

### Executar

```bash
pip install requests python-dotenv
python omni_bot.py
```

Intervalo entre verificações: 60 s (configurável em `SCAN_INTERVAL_SECONDS` no .env).

### Rodar na nuvem (24/7)

Há **Dockerfile**, **railway.json** e **render.yaml** para deploy. Passo a passo em **[DEPLOY.md](DEPLOY.md)** (Railway, Render, Fly.io, VPS com Docker).

---

## Robô original (Bet365 / BetsAPI)

## Estrutura do Código

| Arquivo | Função |
|---------|--------|
| `bot.py` | Loop principal assíncrono e lógica de decisão |
| `scanner.py` | Captura de dados (Playwright/Bet365 ou API BetsAPI) |
| `analyzer.py` | Cálculos (Poisson) e filtros Over 2.5 / Escanteios |
| `telegram_sender.py` | Envio de alertas formatados no Telegram |
| `config.py` | Configurações (incl. variáveis de ambiente) |

## Requisitos

- Python 3.10+
- Conta Telegram (Bot + Chat ID)
- Opcional: chave BetsAPI para dados ao vivo sem scraping

## Instalação

```bash
cd "c:\Users\Info\ROBO DE CANTO E OVER"
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

Copie `.env.example` para `.env` e preencha:

- `TELEGRAM_BOT_TOKEN`: token do BotFather
- `TELEGRAM_CHAT_ID`: ID do chat/grupo para alertas
- `USE_API` / `BETSAPI_KEY`: se for usar API em vez de Playwright
- `USE_MOCK=true`: para testar com dados fictícios (sem Bet365/API)

## Uso

```bash
# Produção (Playwright ou API conforme .env)
python bot.py

# Teste com dados mock
set USE_MOCK=true
python bot.py
```

O robô roda em loop a cada 60 segundos (configurável por `SCAN_INTERVAL_SECONDS`).

## Lógica de Análise

### Over 2.5 Gols

- Jogo no segundo tempo (minuto ≥ 55)
- Placar total entre 1 e 2 gols
- Índice de perigo (AP1+AP2) elevado
- Pelo menos 3 chutes ao alvo nos últimos 10 minutos
- Probabilidade (Poisson) de Over 2.5 nos minutos restantes ≥ limiar

### Escanteios

- Média de pelo menos 1 canto a cada 8 minutos
- Time com maior posse perdendo ou empatando e pressionando (posse no terço final ≥ 60%)
- Probabilidade de próximo canto (Poisson) ≥ limiar

## Avisos

- **Bet365**: o site pode alterar layout e bloqueios; use API quando possível.
- **Uso responsável**: apenas para fins educacionais e análise; respeite termos de uso das fontes.
