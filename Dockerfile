# OMNI-SCANNER AI - Imagem para rodar na nuvem
FROM python:3.11-slim

WORKDIR /app

# Dependências mínimas para OMNI-SCANNER (imagem menor; sem Playwright)
COPY requirements-cloud.txt .
RUN pip install --no-cache-dir -r requirements-cloud.txt

COPY config.py .
COPY scanner_apisports.py .
COPY omni_analyzer.py .
COPY analise_pressao.py .
COPY omni_telegram.py .
COPY omni_bot.py .

# Variáveis de ambiente devem ser definidas na nuvem (API_KEY, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID)
ENV PYTHONUNBUFFERED=1

CMD ["python", "-u", "omni_bot.py"]
