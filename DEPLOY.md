# Rodar o OMNI-SCANNER AI na nuvem

O robô pode rodar 24/7 em serviços gratuitos ou baratos. Configure as variáveis de ambiente em cada plataforma (nunca commite o `.env`).

---

## Variáveis obrigatórias

| Variável | Descrição |
|----------|-----------|
| `API_KEY` | Chave da API-Sports (api-football.com) |
| `TELEGRAM_TOKEN` | Token do bot (@BotFather) |
| `TELEGRAM_CHAT_ID` | ID do chat (@userinfobot) |
| `SCAN_INTERVAL_SECONDS` | Opcional; padrão 60 |

---

## 1. Railway (recomendado – simples)

1. Crie conta em [railway.app](https://railway.app).
2. **New Project** → **Deploy from GitHub repo** (conecte o repositório) ou **Empty Project** e depois **Deploy from GitHub**.
3. Se não usar GitHub: **Empty Project** → **Add Service** → **Dockerfile** e cole o conteúdo do `Dockerfile` (ou faça upload do projeto).
4. Em **Variables** do serviço, adicione:
   - `API_KEY`
   - `TELEGRAM_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - (opcional) `SCAN_INTERVAL_SECONDS=60`
5. **Deploy**. O worker sobe e o robô fica rodando. Em **Settings** → **Restart** pode ativar reinício automático em falha.

**Limite gratuito:** ~500 h/mês. Para um worker 24/7 pode ser necessário plano pago (ou usar Render).

---

## 2. Render.com (worker gratuito com limite)

1. Crie conta em [render.com](https://render.com).
2. **Dashboard** → **New** → **Background Worker**.
3. Conecte o repositório GitHub do projeto (ou use **Docker** e informe a URL do repositório).
4. Em **Environment** adicione:
   - `API_KEY`
   - `TELEGRAM_TOKEN`
   - `TELEGRAM_CHAT_ID`
5. **Create Background Worker**. O Render usa o `Dockerfile` se existir na raiz.
6. O worker pode dormir após 15 min de inatividade no plano gratuito; para 24/7 contínuo use plano pago ou considere outra opção.

---

## 3. Fly.io (máquina sempre ligada)

1. Instale o [flyctl](https://fly.io/docs/hands-on/install-flyctl/) e faça login: `fly auth login`.
2. Na pasta do projeto:
   ```bash
   fly launch --no-deploy
   ```
   Crie o app (nome, região). Depois:
   ```bash
   fly secrets set API_KEY=suachave TELEGRAM_TOKEN=seutoken TELEGRAM_CHAT_ID=seuchatid
   fly deploy
   ```
3. O robô roda 24/7. No plano gratuito há limites de uso; verifique [fly.io/docs](https://fly.io/docs).

---

## 4. Docker na sua própria VPS (Oracle Cloud, etc.)

Se tiver um servidor (Oracle Cloud Free Tier, AWS, DigitalOcean, etc.):

```bash
# Na pasta do projeto (com Dockerfile e código)
docker build -t omni-scanner .
docker run -d --restart unless-stopped \
  -e API_KEY=sua_chave \
  -e TELEGRAM_TOKEN=seu_token \
  -e TELEGRAM_CHAT_ID=seu_chat_id \
  --name omni-scanner \
  omni-scanner
```

Para ver logs: `docker logs -f omni-scanner`.

---

## 5. Testar a imagem localmente

```bash
docker build -t omni-scanner .
docker run --rm -e API_KEY=xxx -e TELEGRAM_TOKEN=xxx -e TELEGRAM_CHAT_ID=xxx omni-scanner
```

Use `Ctrl+C` para parar. Em produção, use as variáveis reais na nuvem (nunca no código).

---

## Resumo

| Serviço      | Custo        | 24/7 contínuo      | Dificuldade |
|-------------|--------------|--------------------|-------------|
| Railway     | Grátis/pago  | Plano pago         | Fácil       |
| Render      | Grátis/pago  | Worker pode dormir | Fácil       |
| Fly.io      | Grátis/pago  | Sim (com limites)  | Média       |
| VPS + Docker| Grátis/pago  | Sim                | Média       |

Recomendação: comece com **Railway** ou **Render**; se precisar de 24/7 garantido sem dormir, use **Fly.io** ou uma **VPS com Docker**.
