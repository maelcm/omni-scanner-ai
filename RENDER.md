# Deploy do OMNI-SCANNER AI no Render.com

Passo a passo para rodar o robô 24/7 como **Background Worker** no Render.

---

## Pré-requisitos

1. Conta no [Render](https://render.com) (login com GitHub).
2. Código do projeto no **GitHub** (crie um repositório e faça push do projeto).
3. Variáveis que você já tem: `API_KEY`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`.

---

## Passo 1: Subir o projeto no GitHub

Se ainda não tiver o repositório:

```bash
cd "c:\Users\Info\ROBO DE CANTO E OVER"
git init
git add .
# Não commite o .env (ele já está no .gitignore ou deve estar)
git commit -m "OMNI-SCANNER AI"
```

No GitHub, crie um repositório novo (ex.: `omni-scanner-ai`) e siga as instruções para conectar e dar push:

```bash
git remote add origin https://github.com/SEU_USUARIO/omni-scanner-ai.git
git branch -M main
git push -u origin main
```

**Importante:** não faça commit do arquivo `.env`. Se ele for listado no `git status`, adicione ao `.gitignore`:

```bash
echo .env >> .gitignore
git add .gitignore
git commit -m "Ignorar .env"
git push
```

---

## Passo 2: Criar o Background Worker no Render

1. Acesse [dashboard.render.com](https://dashboard.render.com) e faça login.
2. Clique em **New +** → **Background Worker**.
3. Conecte o GitHub se ainda não estiver conectado (**Connect account** / **Configure account**).
4. Em **Connect repository**, escolha o repositório do projeto (ex.: `omni-scanner-ai`).
5. Preencha:
   - **Name:** `omni-scanner-ai` (ou outro nome).
   - **Region:** escolha a mais próxima (ex.: Oregon).
   - **Branch:** `main`.
   - **Runtime:** **Docker** (obrigatório para usar o Dockerfile).
   - **Dockerfile Path:** `./Dockerfile` (deixe em branco se o Dockerfile estiver na raiz; o Render usa por padrão).
6. Em **Environment Variables**, clique em **Add Environment Variable** e adicione:

   | Key                 | Value                    |
   |---------------------|--------------------------|
   | `API_KEY`           | sua chave API-Sports     |
   | `TELEGRAM_TOKEN`    | token do @BotFather      |
   | `TELEGRAM_CHAT_ID`  | ID do chat (@userinfobot)|

   Opcional:
   - `SCAN_INTERVAL_SECONDS` = `60`
7. Em **Advanced**, se quiser:
   - **Auto-Deploy:** Yes (deploy automático a cada push no `main`).
8. Clique em **Create Background Worker**.

---

## Passo 3: Deploy

- O Render vai clonar o repositório, buildar a imagem com o `Dockerfile` e iniciar o worker.
- Acompanhe em **Logs**. Você deve ver algo como:
  ```
  OMNI-SCANNER AI iniciado (intervalo=60s)
  --- Verificação OMNI-SCANNER ---
  ```
- Quando o limite diário da API for atingido, o robô vai esperar 30 min e tentar de novo (sem encerrar).

---

## Atualizar o robô depois

- Basta dar **push** no `main` (com **Auto-Deploy** ativado o Render faz um novo deploy).
- Ou em **Manual Deploy** → **Deploy latest commit**.

---

## Limites do plano gratuito

- O worker pode ser **pausado** após ~15 min de “inatividade” (o nosso fica rodando em loop, então costuma contar como ativo).
- Há limite de **750 h/mês** no free tier; um worker 24/7 usa ~720 h/mês, então fica no limite.
- Se precisar de mais estabilidade ou horas, use o plano **Starter** (pago).

---

## Resumo rápido

| Onde              | O quê |
|-------------------|--------|
| Render Dashboard  | New → Background Worker → Repo → Runtime: **Docker** |
| Variáveis         | `API_KEY`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` |
| Deploy            | Automático ao criar; depois, a cada push (se Auto-Deploy estiver on) |

Se algo falhar, confira os **Logs** do serviço no Render e garanta que as três variáveis estão preenchidas.
