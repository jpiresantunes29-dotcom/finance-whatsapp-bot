# Finance WhatsApp Bot

Chatbot de finanças pessoais que funciona diretamente no WhatsApp. Sem planilha, sem app para instalar — basta mandar uma mensagem e o gasto é registrado automaticamente.

---

## O problema que resolve

Controlar gastos é tedioso quando exige abrir um app, navegar menus e preencher formulários. O resultado é que a maioria das pessoas abandona o controle financeiro poucos dias depois de começar.

Este bot elimina esse atrito: a interface é o WhatsApp, que você já usa. Você manda uma mensagem no mesmo instante em que gasta — "café 8" na saída da padaria, "uber 32" ao desembarcar. O bot registra, classifica e confirma em segundos.

---

## Para quem é

- Pessoas que querem controlar gastos sem instalar mais um aplicativo
- Quem já tentou planilhas ou apps de finanças e desistiu pela fricção
- Desenvolvedores que querem um ponto de partida para bots financeiros com WhatsApp

---

## Como funciona

```
Você                      Bot
 │                          │
 │── "café 8,50" ──────────>│
 │                          │  1. Recebe via Evolution API (webhook)
 │                          │  2. Faz parse da mensagem (regex + keywords)
 │                          │  3. Classifica categoria: alimentação
 │                          │  4. Salva no banco de dados
 │<─ "Alimentação - R$8,50" │  5. Responde via Evolution API
```

O número de telefone é o identificador do usuário — não há cadastro nem login.

---

## Exemplos reais de uso

**Registrar gastos:**

```
Você:  café 8,50
Bot:   Gasto registrado: Alimentação - R$8,50

Você:  uber 32
Bot:   Gasto registrado: Transporte - R$32,00

Você:  mercado 189,90
Bot:   Gasto registrado: Mercado - R$189,90

Você:  aluguel 1500
Bot:   Gasto registrado: Contas - R$1.500,00
```

**Consultar gastos:**

```
Você:  hoje
Bot:   Gastos de hoje:
       Alimentação: R$8,50
       Transporte: R$32,00
       Total: R$40,50

Você:  semana
Bot:   Gastos de esta semana:
       Mercado: R$189,90
       Alimentação: R$43,00
       Transporte: R$64,00
       Total: R$296,90

Você:  mes
Bot:   Gastos de este mês:
       Contas: R$1.500,00
       Mercado: R$320,00
       ...
```

---

## Categorias reconhecidas automaticamente

| Categoria    | Palavras-chave                                                         |
|---|---|
| Alimentação  | café, almoço, janta, lanche, restaurante, ifood, pizza, padaria...    |
| Transporte   | uber, 99, taxi, ônibus, metrô, gasolina, combustível, estacionamento... |
| Lazer        | cinema, bar, show, netflix, spotify, viagem, jogo, festa...           |
| Mercado      | mercado, supermercado, feira, hortifruti, compras...                  |
| Contas       | aluguel, água, luz, energia, internet, telefone, boleto, fatura...    |
| Outros       | *(fallback para qualquer gasto não identificado)*                     |

---

## Arquitetura

```
POST /webhook/evolution   ← Evolution API (WhatsApp)
POST /webhook/whatsapp    ← webhook direto (testes locais)
          │
     routes.py            camada HTTP fina; delega ao service
          │
     services.py          orquestração: parse → salva → monta resposta
       ├── parser.py       extrai valor + classifica categoria via regex/keywords
       ├── models.py       modelo Transaction (SQLAlchemy)
       └── integration.py  cliente HTTP para a Evolution API (envia respostas)
          │
     database.py          fábrica de sessão SQLAlchemy (SQLite dev / PostgreSQL prod)
```

**Decisões de design relevantes:**

- `user_id` é o número de telefone — sem modelo de usuário, sem autenticação
- Parser segue o fluxo: `extract_amount()` → `classify_category()` → `extract_description()` — cai em `outros` se não reconhecer
- Deduplicação de mensagens via tabela `ProcessedMessage` (evita duplo registro em redeliveries do webhook)
- `EVOLUTION_AUTO_REPLY=false` desativa o envio de respostas (útil em testes)

---

## Funcionalidades

- Registro de gastos por mensagem de texto livre
- Classificação automática em categorias
- Consulta de gastos por período: hoje, semana, mês
- Resumo por categoria
- Dashboard via API com estatísticas mensais
- Exportação de histórico em CSV
- Deduplicação de mensagens (idempotência no webhook)
- Suporte a valores no formato brasileiro: `8,50`, `1.200,00`

---

## Stack

| Camada         | Tecnologia                            |
|---|---|
| API            | FastAPI + Uvicorn                     |
| Banco de dados | SQLite (dev) / PostgreSQL (prod)      |
| ORM            | SQLAlchemy                            |
| WhatsApp       | Evolution API                         |
| Deploy         | Railway                               |
| HTTP client    | httpx                                 |

---

## Endpoints da API

| Método | Rota                              | Descrição                         |
|---|---|---|
| `GET`  | `/health`                         | Health check                      |
| `POST` | `/webhook/whatsapp`               | Webhook direto (testes)           |
| `POST` | `/webhook/evolution`              | Webhook da Evolution API          |
| `GET`  | `/summary`                        | Resumo por período                |
| `GET`  | `/statistics/monthly`             | Estatísticas mensais              |
| `GET`  | `/dashboard`                      | Dashboard do usuário              |
| `GET`  | `/transactions/export`            | Exportar histórico em CSV         |
| `POST` | `/integrations/evolution/setup`   | Registrar webhook na Evolution    |

Documentação interativa disponível em `/docs` (Swagger UI).

---

## Rodando localmente

**1. Dependências:**

```bash
source .venv/Scripts/activate
pip install -r requirements.txt
```

**2. Configuração:**

```bash
cp .env.example .env
# edite .env com suas credenciais da Evolution API
```

**3. Servidor:**

```bash
uvicorn app.main:app --reload
```

API disponível em `http://127.0.0.1:8000` · Swagger em `http://127.0.0.1:8000/docs`

**4. Testes rápidos (PowerShell):**

```powershell
.\scripts\smoke-test.ps1
```

**5. Expor localhost para o webhook (ngrok):**

```powershell
.\scripts\set-ngrok-url.ps1
```

---

## Variáveis de ambiente

| Variável               | Descrição                                              | Exemplo                          |
|---|---|---|
| `DATABASE_URL`         | URL do banco de dados                                  | `sqlite:///./finance.db`         |
| `EVOLUTION_BASE_URL`   | Endereço do servidor Evolution API                     | `http://localhost:8080`          |
| `EVOLUTION_API_KEY`    | Chave de autenticação da Evolution API                 | `sua-chave-aqui`                 |
| `EVOLUTION_INSTANCE`   | Nome da instância WhatsApp                             | `meu-bot`                        |
| `EVOLUTION_AUTO_REPLY` | Habilita envio de respostas pelo bot (`true`/`false`)  | `true`                           |

---

## Deploy no Railway

1. Suba o repositório no GitHub
2. Crie um projeto no Railway apontando para o repositório
3. Configure as variáveis de ambiente no painel do Railway
4. Gere um domínio público em **Settings → Networking**
5. Use o domínio gerado como URL do webhook na Evolution API

O `railway.json` já está configurado com o comando de start e health check.

---

## Evolução futura

O MVP atual registra e consulta gastos. As próximas etapas naturais são:

- **Metas e limites por categoria** — alertar quando o gasto mensal em alimentação ultrapassar um limite definido
- **Gráficos e relatório mensal** — PDF ou imagem enviada automaticamente no fim do mês
- **Recorrentes automáticos** — registrar aluguel, assinaturas e contas fixas sem precisar enviar mensagem
- **Multi-usuário real** — isolamento por instância, onboarding via bot
- **Integração com Open Finance** — importar extratos bancários automaticamente
- **Comandos de edição** — corrigir ou deletar o último gasto registrado
- **NLP mais robusto** — substituir regex por modelo de linguagem para frases mais complexas (ex: "paguei 150 no dentista")
