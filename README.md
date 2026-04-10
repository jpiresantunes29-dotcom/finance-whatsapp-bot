# Finance WhatsApp Bot

MVP de um chatbot financeiro em FastAPI para registrar gastos pessoais enviados por mensagens de WhatsApp.

## O que o projeto faz

- Registra gastos a partir de mensagens como `cafe 12` e `uber 40`
- Classifica gastos automaticamente por categoria
- Retorna resumos por hoje, semana e mes
- Expoe estatisticas mensais, dashboard e exportacao CSV
- Funciona localmente com SQLite por padrao
- Suporta PostgreSQL em ambiente real
- Integra com Evolution API para receber e responder mensagens

## Estrutura

```text
finance-whatsapp-bot/
|-- app/
|   |-- __init__.py
|   |-- database.py
|   |-- integration.py
|   |-- main.py
|   |-- models.py
|   |-- parser.py
|   |-- routes.py
|   |-- services.py
|   `-- settings.py
|-- .env.example
|-- requirements.txt
`-- README.md
```

## Requisitos

- Python 3.11, 3.12 ou 3.13
- Opcional: PostgreSQL 14+
- Opcional: instancia ativa na Evolution API

## Rodando localmente

### 1. Entre na pasta

```powershell
cd "C:\Users\atana\OneDrive\Documentos\New project\finance-whatsapp-bot"
```

### 2. Ative o ambiente virtual

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Suba a API

```powershell
uvicorn app.main:app --reload
```

### 4. Acesse

- API: `http://127.0.0.1:8000`
- Swagger: `http://127.0.0.1:8000/docs`

## Teste rapido

Registrar gasto:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/webhook/whatsapp" `
  -ContentType "application/json" `
  -Body '{"user_id":"5511999999999","message":"cafe 12"}'
```

Consultar resumo:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/summary?user_id=5511999999999&period=today"
```

## Configuracao local

Por padrao a aplicacao usa SQLite em `finance.db`.

Variaveis disponiveis em [`.env.example`](C:\Users\atana\OneDrive\Documentos\New project\finance-whatsapp-bot\.env.example):

```env
DATABASE_URL=sqlite:///./finance.db
APP_ENV=development
APP_BASE_URL=http://127.0.0.1:8000
EVOLUTION_BASE_URL=
EVOLUTION_API_KEY=
EVOLUTION_INSTANCE=
EVOLUTION_WEBHOOK_SECRET=
EVOLUTION_AUTO_REPLY=true
```

## Usando PostgreSQL

Crie o banco:

```sql
CREATE DATABASE finance_bot;
```

Defina a conexao:

```powershell
$env:DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/finance_bot"
```

## Configuracao real com Evolution API

Preencha as variaveis:

```powershell
$env:APP_BASE_URL="https://seu-dominio-publico"
$env:EVOLUTION_BASE_URL="https://sua-evolution-api"
$env:EVOLUTION_API_KEY="sua-api-key"
$env:EVOLUTION_INSTANCE="nome-da-instancia"
$env:EVOLUTION_WEBHOOK_SECRET="um-segredo-opcional"
$env:EVOLUTION_AUTO_REPLY="true"
```

Se sua API estiver local, exponha a porta com ngrok, Cloudflare Tunnel ou outro tunel publico.

### 1. Suba a API

```powershell
uvicorn app.main:app --reload
```

### 2. Configure o webhook da Evolution

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/integrations/evolution/setup" `
  -ContentType "application/json" `
  -Body '{}'
```

Esse endpoint registra automaticamente `APP_BASE_URL/webhook/evolution`.

### 3. Fluxo real

- usuario manda mensagem no WhatsApp
- Evolution envia o evento para `POST /webhook/evolution`
- a API extrai telefone e texto
- a mensagem e processada
- a resposta e enviada de volta via `POST /message/sendText/{instance}`

### 4. Seguranca opcional

Se voce definir `EVOLUTION_WEBHOOK_SECRET`, envie o mesmo valor no header `X-Webhook-Secret` da Evolution para a API validar a origem.

## Endpoints principais

- `GET /health`
- `POST /webhook/whatsapp`
- `POST /webhook/evolution`
- `POST /transactions`
- `GET /summary?user_id=...&period=today|week|month`
- `GET /statistics/monthly?user_id=...`
- `GET /dashboard?user_id=...`
- `GET /transactions/export?user_id=...`
- `GET /categories`
- `POST /integrations/evolution/setup`

## Mensagens suportadas

- `cafe 12`
- `uber 40`
- `mercado 89,90`
- `hoje`
- `semana`
- `mes`
- `resumo`
- `categorias`

## Notas sobre a Evolution API

Consultei a documentacao oficial da Evolution API v2 para alinhar a integracao:

- configuracao de webhook: [Set Webhook](https://doc.evolution-api.com/v2/api-reference/webhook/set)
- envio de mensagem de texto: [documentacao da Evolution API](https://doc.evolution-api.com/)

O projeto foi preparado assumindo o evento `MESSAGES_UPSERT` para entrada de mensagens.

## Observacoes

- As tabelas sao criadas automaticamente ao subir a aplicacao
- SQLite ficou como padrao para facilitar testes locais
- Para uso real, prefira PostgreSQL

## Deploy no Railway

O projeto ja esta preparado para deploy com Railway via [railway.json](C:\Users\atana\OneDrive\Documentos\New project\finance-whatsapp-bot\railway.json).

### Variaveis que voce deve configurar no Railway

- `APP_ENV=production`
- `APP_BASE_URL=https://SEU-DOMINIO-DO-RAILWAY`
- `DATABASE_URL=postgresql+psycopg://...`
- `EVOLUTION_BASE_URL=http://SEU-SERVIDOR-OU-IP:8080`
- `EVOLUTION_API_KEY=...`
- `EVOLUTION_INSTANCE=finance-bot`
- `EVOLUTION_WEBHOOK_SECRET=` opcional
- `EVOLUTION_AUTO_REPLY=true`

### Fluxo rapido

1. Suba este repositorio para o GitHub
2. No Railway, crie um projeto e escolha `Deploy from GitHub repo`
3. Selecione este repositorio
4. No servico criado, abra `Variables` e cole as variaveis acima
5. Em `Settings -> Networking`, clique em `Generate Domain`
6. Atualize `APP_BASE_URL` com o dominio publico gerado
7. Redeploy do servico

### Pos-deploy

Quando o servico estiver publico, voce pode registrar o webhook da Evolution assim:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "https://SEU-DOMINIO-DO-RAILWAY/integrations/evolution/setup" `
  -ContentType "application/json" `
  -Body '{}'
```
