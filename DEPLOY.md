# BrewBot — Deployment Guide

Fresh-account deployment for someone who is not Joey.

---

## Prerequisites

- [Railway account](https://railway.app) + `npm install -g @railway/cli` + `railway login`
- [Cognigy trial](https://signup.cognigy.ai) — free, no credit card
- Python 3.11+ for running BDD tests locally

---

## Part 1: FastAPI Backend (Railway)

The backend is fully portable. Deploy it first — you need the URL before wiring Cognigy.

```bash
git clone https://github.com/josephrobertlopez/brewbot
cd brewbot
railway up --service brewbot --detach
railway logs --tail
```

Copy your Railway URL: `https://<your-service>.up.railway.app`

Warm-up check:
```bash
curl https://<your-url>/health
# → {"status": "ok"}
```

**Railway free tier note:** apps sleep after 5 min of inactivity. Run the health check before every demo to wake it up. Cold start is 3–8 seconds.

### Available endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/health` | GET | Health check |
| `/tools/verify_identity` | POST | Validate customer email + order |
| `/tools/get_order` | POST | Fetch order (customer auth required) |
| `/tools/order/{order_id}` | GET | Bot-channel order lookup |
| `/tools/create_rma` | POST | Create return |
| `/tools/workshop_finder` | POST | Age-appropriate Milwaukee events |
| `/tools/log_decision` | POST | Audit log |
| `/xapp/rma` | GET | xApp HTML form (served from Railway) |

### Test the backend

```bash
export MCP_SERVER_URL=https://<your-url>
behave specs/features/ --tags=@contract,~@wip --no-capture -v
```

All `@contract` scenarios should pass. `@wip` scenarios require a live Cognigy session — skip them in CI.

---

## Part 2: Cognigy Flow (manual)

The `cognigy/agent/` export is a 4-node stub with account-specific MongoDB IDs — **do not import it**. Recreate the flow manually using the code in this repo.

### 2a. Create the agent

1. Log into [trial.cognigy.ai](https://trial.cognigy.ai)
2. Create a new **Agent** → new **Flow** named `Main Flow`
3. Set the locale to `en-US`

### 2b. Add flow nodes (in order)

```
Start → [Say] BrewBot Greeting → [Code] BrewBot Logic → End
```

**Say node — greeting text:**
```
Hi! I'm BrewBot, DrinkForge's support assistant.
Give me your order number (like DF-2847) to check status,
ask about returns, or any product question!
```

**Code node — two options:**

Option A (standalone, no Railway): paste `cognigy/brewbot_code_node.js` verbatim.
Works without Railway but uses `Math.random()` for RMA IDs — fine for offline demo.

Option B (Railway-integrated): paste the `config.script` from `cognigy/agent/flows/Main Flow/en-US/chart.json`.
Find the line `const MCP = 'https://brewbot-production.up.railway.app'` and replace with your Railway URL.
This version calls Railway for real RMA IDs and identity verification.

### 2c. xApp for RMA

The xApp HTML is served from Railway — no file import needed.

1. Add an `xApp: Show HTML` node in the flow before the Code node triggers
2. Set the xApp URL to: `https://<your-railway-url>/xapp/rma`
3. Mark it `isEntryPoint: true` so GoTo nodes can target it
4. Add a GoTo node from the Code node RMA branch → xApp node

The form reads order items from `context.last_order.items` injected via CognigyScript.

### 2d. Language support

Add a second locale (`es`) in Flow → Locales. The Code node already handles language switching
via `context.lang_pref = 'es'` — no separate ES nodes needed for the basic flow.

---

## Part 3: Knowledge Store (Cognigy)

The 12 FAQ entries are in `data/mock/faq.json`.

1. Cognigy UI → **Knowledge Store** → Create new store named `brewbot-kb`
2. Add each FAQ entry as a separate **Text** chunk — paste the `answer` field as the chunk content
3. Set the `question` field as the chunk title
4. In your flow, add a **Search Extract Output** node before the Code node fallback
5. Connect: if no order number found → Search `brewbot-kb` → output result

All 12 chunks should be indexed. Cognigy uses `nomic-embed-text` (768-dim) for similarity search on trial.

---

## Part 4: Webchat

1. Cognigy UI → Deploy → **Webchat** → Create endpoint
2. Copy the **Webchat URL** (inject endpoint) for BDD tests
3. Copy the **Webchat embed snippet** for browser testing

```bash
export COGNIGY_WEBCHAT_URL=https://webchat-trial.cognigy.ai/...
behave specs/features/ --tags=@contract,~@wip --no-capture -v
```

---

## Demo test data

| Order | Customer | Age | Status | Guardrail |
|-------|----------|-----|--------|-----------|
| DF-2847 | Miguel Rodriguez (miguel@example.com) | 34 | delivered | none — full access |
| DF-1203 | Alex Chen (alex@example.com) | 19 | shipped | age gate → workshops |
| DF-3301 | Torres (torres@example.com) | 41 | pending | duty gate → support email |

---

## Environment variables

```bash
export MCP_SERVER_URL=https://<your-railway-url>
export COGNIGY_WEBCHAT_URL=https://<your-cognigy-inject-url>

# Optional — only if using Airtable backend instead of mock JSON
export AIRTABLE_API_KEY=your_key
export AIRTABLE_BASE_ID=your_base_id
```

---

## Swapping mock data → Airtable

The `mock_client.py` and a future `airtable_client.py` expose identical function signatures.
To swap: change the import in `main.py` from `mock_client` to `airtable_client`.
No other changes needed — the L0 interface is identical by design.

See `specs/features/airtable_client.feature` for the Airtable contract tests.
