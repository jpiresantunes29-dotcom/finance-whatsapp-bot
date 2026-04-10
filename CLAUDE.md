# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MVP personal finance chatbot that parses natural-language WhatsApp messages (e.g., `cafe 12`, `uber 40`) to register expenses, classify them into categories, and return spending summaries. Integrates with WhatsApp via the **Evolution API**.

## Development Commands

```bash
# Activate virtual environment (bash)
source ".venv/Scripts/activate"

# Run with auto-reload
uvicorn app.main:app --reload

# Run smoke tests (PowerShell)
.\scripts\smoke-test.ps1
```

API available at `http://127.0.0.1:8000` · Swagger UI at `/docs`

## Architecture

```
POST /webhook/evolution  (Evolution API → bot)
POST /webhook/whatsapp   (direct HTTP, for testing)
         ↓
    routes.py            # thin layer, calls services
         ↓
    services.py          # orchestration + business logic
      ├── parser.py      # regex extraction + keyword categorization
      ├── models.py      # Transaction SQLAlchemy model
      └── integration.py # Evolution API HTTP client (httpx)
         ↓
    database.py          # SQLAlchemy session factory (SQLite dev / PostgreSQL prod)
```

`app/main.py` initializes FastAPI, auto-creates all DB tables, and registers the router.

## Key Design Details

- **Single DB model**: `Transaction` (user_id, amount, category, description, timestamp). No user model — `user_id` is the WhatsApp phone number string.
- **Parser flow**: `extract_amount()` → `classify_category()` (keyword match) → `extract_description()`. Falls back to category `outros`.
- **Commands vs. transactions**: `parser.py` distinguishes commands (`hoje`, `semana`, `mes`, `resumo`, `categorias`) from expense entries before any DB write.
- **Dual webhook**: `/webhook/evolution` unwraps the Evolution API envelope and delegates to the same logic as `/webhook/whatsapp`.
- **Auto-reply**: controlled by `EVOLUTION_AUTO_REPLY` env var; `integration.py` sends reply messages back through Evolution API.

## Environment Variables

See `.env.example`. Key vars:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLite (`sqlite:///./finance.db`) or PostgreSQL URL |
| `EVOLUTION_BASE_URL` | Evolution API host |
| `EVOLUTION_API_KEY` | Evolution API key |
| `EVOLUTION_INSTANCE` | WhatsApp instance name |
| `EVOLUTION_AUTO_REPLY` | `true`/`false` — whether bot sends WhatsApp replies |

## Deployment

Configured for **Railway.app** (`railway.json`). Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Health check: `GET /health`. For local public tunneling, use `.\scripts\set-ngrok-url.ps1`.
