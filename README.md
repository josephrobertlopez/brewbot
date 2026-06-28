# BrewBot — Cognigy FDE Demo

A production-grade conversational AI bot built on **Cognigy.AI** demonstrating enterprise patterns for a Field Demo Engineer interview (June 30, 2026).

BrewBot is a customer service bot for *DrinkForge*, a fictional brewing equipment company. It handles order lookups, FAQ retrieval, multilingual interactions, guardrail enforcement, and a full xApp-native return (RMA) flow — all backed by a FastAPI MCP server deployed on Railway.

---

## Methodology

This project was built using **Lattice-Driven Development (LDD)** — a spec-first methodology where the dependency graph is the specification. Every feature was written as a Behave BDD contract before any implementation code was produced.

```
📄 .feature file (RED)  →  🔨 implementation  →  ✅ GREEN  →  push
```

See: [Lattice-Driven Development — the dependency graph IS the spec](https://gist.github.com/josephrobertlopez/f788854a08a15158c5548191aac4cd87)

### Lattice (Build Order)

```
mock_data, airtable_client   (L0 — data backends, no deps)
          ↓
      mcp_server              (L1 — FastAPI server)
          ↓
       guardrail              (L1 — age-gate, duty-gate, policy enforcement)
          ↓
 idv_node  faq_node  lang_switch  workshop_finder   (L2 — functional nodes)
          ↓
      order_node              (L3 — requires IDV)
          ↓
       rma_node               (L3 — requires order)
          ↓
      xapp_node               (L4 — Cognigy xApp product-selection UI)
          ↓
        graph                 (L5 — E2E integration, @wip)
          ↓
teleprompter  cicd            (L5b/L6 — demo tooling + CI/CD pipeline)
          ↓
     live_update              (L6 — push-to-deploy demo moment)
```

### Build Status

| Node | Status |
|------|--------|
| mock_data | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| airtable_client | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| mcp_server | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| guardrail | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| idv_node | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| faq_node | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| lang_switch | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| workshop_finder | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| order_node | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| rma_node | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| xapp_node | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| graph | ![RED](https://img.shields.io/badge/status-RED-red) (E2E — @wip, verified manually) |
| teleprompter | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| cicd | ![GREEN](https://img.shields.io/badge/status-GREEN-brightgreen) |
| live_update | ![RED](https://img.shields.io/badge/status-RED-red) (pending first deploy) |

---

## Architecture

```
[Cognigy Webchat]
       |
       | xApp SDK / HTTP Request nodes
       v
[Cognigy Flow — trial.cognigy.ai]
       |
       | Router Code → Lookup → nodes
       |
       +-- Order Status → GET /tools/order/{id}
       +-- FAQ          → Knowledge Search (brewbot-kb)
       +-- RMA flow     → xApp: Show HTML → POST /tools/create_rma
       +-- Lang switch  → Spanish persona
       +-- Guardrails   → age-gate, active-duty gate
       |
       v
[FastAPI MCP Server — Railway]
  https://brewbot-production.up.railway.app
       |
       v
[Mock data / Airtable (future)]
```

### Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| Mock JSON → Airtable swap | L0 interface is identical; swap without touching L1+ |
| xApp inline HTML | No URL redirect needed; items injected via CognigyScript |
| GoTo + isEntryPoint fan-in | Cognigy flow is a strict tree; this is the canonical merge pattern |
| Railway free tier | Zero ops overhead for demo; cold-start warm-up protocol in runbook |
| Guardrails in `guardrail` node | Policy enforcement decoupled from business logic |

---

## Cognigy Flow Patterns

### Context Injection into xApp HTML

The `xApp: Show HTML` node has no Template Data field on trial. Items are injected via CognigyScript interpolation in a JSON script tag:

```html
<script id="rma-items" type="application/json">{{context.xapp_items}}</script>
```

Set upstream: `context.xapp_items = JSON.stringify(context.last_order.items);`

Read in JS: `JSON.parse(document.getElementById('rma-items').textContent)`

### xApp Submit Payload Path

`SDK.submit({ selected_product: "Auto-Siphon Kit" })` arrives at:
```
input.data._cognigy._app.payload.selected_product
```

NOT the flat `input.data.selected_product`.

### HTTP Response Unwrapping

Every HTTP Request node response is wrapped:
```javascript
{ result: <actual_body>, statusCode: 200 }
```
Always read `context.myVar.result` — not `context.myVar`.

---

## Browser Automation via CDP

The Cognigy flow was developed and debugged using **Chrome DevTools Protocol (CDP)** — connecting a Playwright agent directly to the live Cognigy UI browser session. This enabled programmatic node editing without re-authentication.

Key patterns: Monaco editor clippaste, xApp iframe tree traversal, in-browser Management API fetch.

See: [CDP + Playwright Skill Methodology](https://gist.github.com/josephrobertlopez/615f7346268b5e8f2f51b420fb6f9ede)

---

## BDD Contracts

All behavioral contracts live in `specs/features/`. Run the CI suite:

```bash
behave specs/features/ --tags=@contract,~@wip
```

| Tag | Meaning |
|-----|---------|
| `@contract` | Core behavioral contract — runs in CI |
| `@wip` | Cognigy-UI-only — verified manually, skipped in CI |
| `@edge` | Boundary condition |

---

## Knowledge Management (OKF)

Project knowledge is stored as [Open Knowledge Format (OKF)](https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing/) bundles — vendor-neutral markdown with YAML frontmatter, portable across tools and sessions.

Each technology used in this project has a corresponding OKF reference document covering what it is, how it was used, and all gotchas discovered:

| Document | Coverage |
|----------|---------|
| [Cognigy Platform](https://github.com/josephrobertlopez/brewbot) | Flow architecture, node types, CognigyScript, HTTP wrapping, all gotchas |
| [Cognigy xApp SDK](https://github.com/josephrobertlopez/brewbot) | `window.SDK` global, context injection, submit payload path |
| [Cognigy Management API](https://github.com/josephrobertlopez/brewbot) | Undocumented `/management-ui/v1.0` API, referenceId vs `_id` |
| [CDP / Playwright](https://gist.github.com/josephrobertlopez/615f7346268b5e8f2f51b420fb6f9ede) | connectOverCDP, Monaco trick, xApp iframe tree |
| [Railway](https://github.com/josephrobertlopez/brewbot) | Deploy workflow, cold start, `railway.toml` |
| [FastAPI + Pydantic](https://github.com/josephrobertlopez/brewbot) | Endpoints, CORS, `$PORT` binding |
| [Behave BDD + LDD](https://gist.github.com/josephrobertlopez/f788854a08a15158c5548191aac4cd87) | Gherkin, step defs, lattice methodology |

---

## Credential Management (rbw + secrets-router)

All credentials used during the build — Cognigy API key, Railway token, GitHub token — were managed via **[rbw](https://github.com/doy/rbw)** (Rust BitWarden CLI) and a local **secrets-router MCP server** that issues opaque handles instead of raw values.

No credential ever appeared in a shell variable, Claude context window, log file, or git history.

```
[secrets-router MCP]
  secure_fetch("rbw", "cognigy-api-key")
       ↓
  handle: "handle:abc123..."   ← opaque, never the real value
       ↓
  secure_fill(handle, "#api-key-input")
       ↓
  CDP injects directly into browser field — value never surfaces
```

This pattern was used for:
- `cognigy-api-key` → Cognigy Management API calls during flow editing
- `cognigy-webchat-url` → Webchat endpoint token
- `kronos-token` → GPU gateway (Jacob's server) for model inference
- `github-token` → push authentication

The secrets-router MCP runs locally. `rbw` syncs from BitWarden vault on-demand (no plaintext on disk). Credentials are scoped to a 300s TTL handle and never returned in MCP responses.

---

## Setup

### Local dev

```bash
pip install -e ".[dev]"
uvicorn src.mcp_server.main:app --reload --port 8000
behave specs/features/ --tags=@contract,~@wip
```

### Deploy to Railway

```bash
railway up --service brewbot --detach
railway logs --tail
```

### Warm up before demo

```bash
curl https://brewbot-production.up.railway.app/health
```

---

## Project Layout

```
brewbot/
├── lattice.py              # THE SPEC — dependency graph
├── .ldd/                   # Build status per node (GREEN/RED/INVALID)
├── specs/features/         # BDD contracts (.feature files)
│   └── steps/              # Step implementations
├── src/mcp_server/
│   ├── main.py             # FastAPI app + endpoints
│   └── mock_client.py      # Data layer (swap → airtable_client for prod)
├── cognigy/                # Flow export + node code snapshots
├── data/mock/              # Mock JSON (orders, customers, products, returns)
├── railway.toml            # Deployment config
└── pyproject.toml          # Deps + tool config
```

---

## References

| Source | Link |
|--------|------|
| Lattice-Driven Development (LDD) | https://gist.github.com/josephrobertlopez/f788854a08a15158c5548191aac4cd87 |
| CDP + Playwright Skill Methodology | https://gist.github.com/josephrobertlopez/615f7346268b5e8f2f51b420fb6f9ede |
| Open Knowledge Format (OKF) | https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing/ |
| rbw — Rust BitWarden CLI | https://github.com/doy/rbw |
| Cognigy.AI Platform | https://docs.cognigy.com |
| Cognigy xApp SDK | https://docs.cognigy.com/ai/build/xApp/overview/ |
| Railway | https://railway.app |
| FastAPI | https://fastapi.tiangolo.com |
| Behave BDD | https://behave.readthedocs.io |
| Playwright | https://playwright.dev |
