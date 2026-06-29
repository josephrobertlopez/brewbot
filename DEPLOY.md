# BrewBot Deployment Guide

## Current Deployment

BrewBot is **live in production**:
- **Backend:** https://brewbot-production.up.railway.app (FastAPI + MCP server)
- **Frontend:** trial.cognigy.ai (Cognigy AI Platform — trial account)
- **Public interface:** Cognigy Webchat embed (currently internal-facing, no public URL)

---

## Deploying Backend Updates to Railway

### Prerequisites

- Railway CLI installed: `pip install railway` or `brew install railway`
- Railway project linked: `railway link` (one-time setup)
- Environment variables set in Railway dashboard:
  - `AIRTABLE_API_KEY` (currently unused — using mock_client.py)
  - `AIRTABLE_BASE_ID` (currently unused)

### Deploy Flow

```bash
# 1. Commit your changes (CI runs @contract tests)
git add .
git commit -m "feat: description"

# 2. Push to main (GitHub Actions runs BDD suite)
git push origin main

# 3. Deploy to Railway (from brewbot/ root)
railway up --service brewbot --detach

# 4. Verify health endpoint
curl https://brewbot-production.up.railway.app/health
# Expected: {"status": "ok"}

# 5. Warm up before demo (first request may cold-start)
curl https://brewbot-production.up.railway.app/tools/verify_identity \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"customer_id":"cust-001"}'
```

---

## Cold Start Behavior

Railway's free tier spins down idle containers. First request after idle (~5-15 min) takes ~3-5 seconds. **Warmup before demo:**

```bash
# In your pre-demo checklist:
curl https://brewbot-production.up.railway.app/health && \
curl https://brewbot-production.up.railway.app/tools/get_order -H "Content-Type: application/json" -d '{"order_id":"DF-2847","customer_id":"cust-001"}'
```

If cold-start is an issue for the demo, upgrade to Railway's paid tier ($5/month, always-on).

---

## Cognigy Flow Deployment

The **entire Cognigy agent is exported to git as Infrastructure-as-Code** via the
official `@cognigy/cognigy-cli`. The live flow, endpoint config, locales, and
intents are cloned into `cognigy/agent/` — so the repo is a faithful snapshot of
what runs on trial.cognigy.ai (no drift between docs and reality).

| Path | What it is |
|------|------------|
| `cognigy/agent/flows/Main Flow/en-US/chart.json` | The live flow graph (router, Lookup, HTTP nodes, xApp) |
| `cognigy/agent/endpoints/BrewBot Webchat/config.json` | Webchat endpoint settings (no secrets; URLToken is the public chat token) |
| `cognigy/agent/flows/Main Flow/en-US/intents.json` | NLU intents |
| `cognigy/brewbot_router_node.js` | Human-readable source of the Router Code node (paste-on-edit) |
| `/mcp_server/main.py` | Backend the HTTP Request nodes call (`/tools/get_order`, `/tools/create_rma`, `/xapp/rma`, …) |

### Config file (gitignored — never commit API key)

Create `/path/to/cog-config.json` outside the repo:
```json
{
  "baseUrl": "https://api-trial.cognigy.ai",
  "apiKey": "<key from trial.cognigy.ai/me → API Keys>",
  "agent": "6a3dad12d27c82ba3cca9b9e",
  "agentDir": "./cognigy/agent",
  "playbookTimeoutSeconds": 60
}
```

### Pulling the live agent into git (clone)

```bash
cognigy clone -c /path/to/cog-config.json -y   # live → cognigy/agent/
```

### Pushing repo changes back to live (restore)

```bash
cognigy restore -c /path/to/cog-config.json -y  # cognigy/agent/ → live  (patches existing nodes)
```

### New-project bootstrap (create nodes from scratch)

`cognigy restore` only PATCHes existing nodes — it silently skips nodes whose `_id` isn't in the live flow. For a fresh project or when nodes are added to chart.json:

```bash
python scripts/cognigy_bootstrap.py --config /path/to/cog-config.json
# Creates missing nodes via REST API, wires them, then:
cognigy clone -c /path/to/cog-config.json -y   # capture real IDs
```

### Editing the flow by hand

1. **Edit in Cognigy UI** (trial.cognigy.ai → brewcrafting → Main Flow → nodes)
2. **Verify in Webchat** (test message, check response)
3. **`cognigy clone`** to pull the change back into git (keeps repo == live)

### Current Flow Structure

```
Router (Code node)
  ↓
Lookup by intent
  ├─ order_status → HTTP Request → GET /tools/order/{id}
  ├─ rma → HTTP Request → POST /tools/create_rma
  ├─ faq → Say (inline FAQ, keyword-matched in Router Code)
  ├─ lang_switch → Say (Spanish persona response)
  ├─ workshop → HTTP Request (POST /tools/workshop_finder) → Code (format events)
  └─ guardrail → age-gate check (22+ allowed, <22 → redirect)
       ↓
   xApp: Show HTML → POST to /xapp/rma on submit
```

---

## Known Limitations & TODOs

### 1. Knowledge AI Embedding Dimension Lock (RESOLVED VIA DETERMINISTIC FAQ)

**Status:** Documented in README.md — **Knowledge AI is NOT used**. FAQ is deterministic keyword matching in the Router Code node (`/cognigy/brewbot_router_node.js` lines 30–43).

**Reason:** Cognigy trial's Knowledge AI vector index is locked to 768-dim (nomic-embed-text), and no cloud embedding model produces 768-dim vectors. Rather than ship a feature that could never work, we shifted to reliable keyword matching.

**No further action needed** — this is the permanent solution.

---

### 2. Workshop Finder HTTP-Node Wiring (DONE — 2026-06-28)

**Live state:**
- Router v3.3 (live): detects workshop intent, sets `context.intent = 'workshop'`
- Switch.case(workshop).next → HTTP Request → Code — wired and verified in chart.json
- Node IDs: Case `6a41eeee...c04`, HTTP `6a41f1f3...b5`, Code `6a41f1f4...d6`

**What the wiring does:**
1. Case node: routes `context.intent == 'workshop'` branch
2. HTTP Request node: `POST https://brewbot-production.up.railway.app/tools/workshop_finder` with `{"customer_age": {{context.customer_age || 25}}}`, stores to `context.workshop_response`
3. Code node: formats `context.workshop_response.result.events` into a human-readable list

**To bootstrap nodes in a new project:**
```bash
python scripts/cognigy_bootstrap.py --config /path/to/cog-config.json
cognigy clone -c /path/to/cog-config.json -y   # sync real IDs back to chart.json
```

---

### 3. Airtable Swap (FUTURE)

Currently using `/src/mcp_server/mock_client.py` — mock JSON data for orders, customers, and products.

**To swap to live Airtable:**
1. Connect Airtable credentials to Railway: `AIRTABLE_API_KEY`, `AIRTABLE_BASE_ID`
2. Replace `mock_client.py` with `airtable_client.py` in `/src/mcp_server/main.py`
3. Redeploy: `railway up --service brewbot`

**Tests will pass unchanged** because the L0 interface (mock_client ↔ airtable_client) is identical.

---

## Reproducibility Statement

This codebase is **honest and reproducible:**

- **Backend logic:** All FastAPI code is in `/src/` with full test coverage (@contract suite)
- **Frontend logic:** Key Cognigy node code is exported to `/cognigy/brewbot_router_node.js` (source of truth)
- **Data:** Mock data in `/data/mock/` mirrors what would be fetched from Airtable
- **CI/CD:** All @contract tests run in GitHub Actions; only tests tagged @wip require manual Cognigy Webchat verification
- **Deployment:** Single command (`railway up`) pushes the entire backend to production

**What's NOT reproducible (and why that's OK):**
- Trial Cognigy flow (project-specific, can't export as IaC)
- **Solution:** Documented node logic in `/cognigy/` + step-by-step canvas editing guide (TODO: add screenshots)

---

## Pre-Demo Checklist

- [ ] Warm up backend: `curl https://brewbot-production.up.railway.app/health`
- [ ] Check Railway logs: `railway logs --tail`
- [ ] Load Cognigy Webchat in browser (refresh if stale)
- [ ] Test a message: "what is your return policy?" (should get FAQ response)
- [ ] Test order lookup: "DF-2847" (should get status + price)
- [ ] Test RMA flow: "return" (should trigger xApp form)
- [ ] Test age-gate: "check order DF-1203" (age 19 in context → 21+ refusal)
- [ ] Test Spanish: "hola" (should switch to Spanish persona)
- [ ] Test workshop: "any brewing events?" (should list 3 Milwaukee events)

---

## Rollback

If a deployment breaks the backend:

```bash
# Revert to last good commit
git revert HEAD
git push origin main

# Railway auto-deploys from main
railway logs --tail  # Watch for new deployment
```

For Cognigy: manually revert nodes in the UI (no rollback automation on trial).

---

## Contacts & References

- **Railway docs:** https://docs.railway.app/
- **Cognigy docs:** https://docs.cognigy.com
- **FastAPI docs:** https://fastapi.tiangelo.com
- **LDD methodology:** https://gist.github.com/josephrobertlopez/f788854a08a15158c5548191aac4cd87

---

## Build Status (as of last update)

Run locally to see the lattice build order:

```bash
python lattice.py
```

Expected output: 11/15 GREEN (mock_data, mcp_server, idv_node, order_node, rma_node, workshop_finder, guardrail, faq_node, lang_switch, xapp_node, cicd)

RED nodes (expected for FDE): airtable_client, teleprompter, graph, live_update (require full integration test setup or future work).
