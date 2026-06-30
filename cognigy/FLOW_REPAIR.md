# BrewBot — Live Flow Repair & Cognigy Trial Platform Bug

**Status (2026-06-29):** Live Main Flow is **DEGRADED** — 13 of 22 nodes present. The
router node is missing, so every webchat message falls through to the catch-all menu.
The fix **cannot** be applied via API/CLI (platform bug, proven below); it must be done
in the Cognigy flow-editor UI.

---

## TL;DR

| Thing | State |
|---|---|
| Webchat behavior | every input → generic "I'm BrewBot…" menu (order/FAQ/etc. all dead) |
| Root cause | **router code node missing** → `context.intent` never set → `Lookup` switch matches nothing → `default` → catchall |
| Backend (Railway) | ✅ healthy — `/health`, `/tools/order/{id}`, `/tools/workshop_finder` all correct |
| REST node-create | ❌ **broken account-wide** (500 `Error while reading ChartData`, code 1003) |
| `cognigy restore` / `push` | ❌ report success, create **0** nodes (patch-only) |
| Editor UI (canvas) | ✅ only working path — uses a CRDT realtime-collaboration WebSocket |
| Fix | add the 9 missing nodes by hand in the editor (router first) — see Runbook |

---

## The flow as designed (22 nodes)

```
Start → router(code) → Lookup(switch, operator cc.intent)
  ├─ case order_status → HTTP Request(GET /tools/order/{{context.order_id_query}}) → order_fmt(code)
  ├─ case faq          → (no-op; router answers FAQ inline + sets intent='faq')
  ├─ case rma          → RMA xApp Setup → Init Session → Show HTML(xApp) → xApp Result → Go To create_rma
  ├─ case rma_confirm  → HTTP Request(POST /tools/create_rma) → rma_confirm_fmt(code)
  ├─ case workshop     → Workshop Finder API(POST /tools/workshop_finder) → workshop_fmt(code)
  └─ default           → catchall(code)  ← the menu you currently always get
```

The **router** is the brain: it regex-classifies `input.text`, sets `context.intent`,
extracts `context.order_id_query`, sets `context.lang_pref`, and answers FAQ inline.
Without it, the switch has nothing to switch on.

## What's actually live (13 nodes)

Present: `Start`, `Lookup`, `Default`, cases `order_status`/`faq`/`rma`/`rma_confirm`,
`HTTP Request`(order), `Code (2)`(order_fmt), `Code (3)`(catchall), `RMA xApp Setup`,
`xApp: Init Session`, `End Node`.

**Missing (9):** `Code`(**router**), `workshop` case, `Workshop Finder API`,
`Format Workshop Events`, `xApp: Show HTML`, `xApp Result`, `Go To: create_rma`,
`HTTP Request (2)`(create_rma), `Code (4)`(rma_confirm_fmt).

---

## The platform bug (why no script/CLI can fix this)

Adding a node calls `POST /new/v2.0/flows/{flowId}/chart/nodes`. On this trial it
**always 500s**, regardless of auth or flow:

| Attempt | Result |
|---|---|
| `POST /chart/nodes` with `X-API-Key` | `500 Error while reading ChartData` (code 1003) |
| `POST /chart/nodes` with the **editor's own Bearer JWT** | `500 Error while reading ChartData` |
| `POST /chart/nodes` on a **brand-new empty flow** (created + deleted to test) | `500 Error while reading ChartData` |
| no auth | `401` |
| `GET /chart`, `GET /chart/nodes/{id}`, `PATCH .../nodes/{id}` | ✅ 200 (read + edit-existing work) |
| `cognigy restore -c …` | "restored" ✅ but live still 13 nodes |
| `cognigy push flow "Main Flow"` | "pushed" ✅ but live still 13 nodes |

**Conclusion:** the REST chart-write path is broken server-side for node *creation*.
The CLI is a thin wrapper over that same REST API — it PATCHes existing nodes (matched by
`_id`) and silently skips the creates, so it claims success while adding nothing. Any tool
that ultimately calls `POST /chart/nodes` hits the same wall. This is **why every prior
rebuild attempt (`cognigy_flow_spec.py`, the builder, the DSL engine) could never have
worked** — they all create through that endpoint.

### Why the editor can still add nodes
The editor does **not** use `POST /chart/nodes` (its own Bearer token 500s there too). It
uses a **CRDT real-time collaboration backend** — auth via `POST /auth/realtimetoken` +
`POST /jwt/collaboration`, then chart edits sync as CRDT (Yjs-style) updates over a
WebSocket. We attempted to replay/inject this: the `Y.Doc` is encapsulated in the bundle's
closures (not on `window`, not found via a 2,872-node React-fiber walk), and replaying CRDT
binary updates against a live doc is hours of fragile work with corruption risk. **Not
pursued.** Human canvas interaction is the supported path.

---

## Repair runbook (do this in the Cognigy flow editor)

> Generate the exact, current, paste-ready version any time with:
> `python3 scripts/cognigy_repair_helper.py --config /tmp/cog-config.json --write-files`
> (writes each missing node's body to `cognigy/dsl/repair/`). Confirm health with
> `python3 scripts/cognigy_flow_doctor.py --config /tmp/cog-config.json`.

**Minimum to revive the demo backbone (order + FAQ + Spanish): add the router only.**

1. Open **Main Flow** → Flow Chart Editor:
   `https://trial.cognigy.ai/project/6a3dad12d27c82ba3cca9b9e/6a3dad12d27c82ba3cca9ba0/flow/6a3e8328d13ddc030fe4bbba/chart`
2. Insert a **Code** node on the edge **between `Start` and `Lookup`** (hover the arrow →
   `+`, or drag a Code node from the library) so it reads `Start → Code → Lookup`.
3. Paste the entire contents of `cognigy/dsl/nodes/router.js` into that node's code editor.
4. It auto-saves over the collaboration WebSocket.
5. Re-test the webchat: `DF-2847` → order card; "how long does shipping take?" → FAQ answer.

**Full restore — also add (in this order), each in its switch branch:**

| # | Add node (label) | Type | Place | Body source |
|---|---|---|---|---|
| 1 | `workshop` | case (value `workshop`) | child of `Lookup` | — |
| 2 | `Workshop Finder API` | httpRequest | after `workshop` | POST `{MCP}/tools/workshop_finder`, body `{"customer_age":25}` |
| 3 | `Format Workshop Events` | code | after `Workshop Finder API` | `cognigy/dsl/nodes/workshop_fmt.js` |
| 4 | `xApp: Show HTML` | setHTMLAppState | after `xApp: Init Session` | `cognigy/dsl/nodes/xapp.html` (body, waitForInput=true) |
| 5 | `xApp Result` | code | after `xApp: Show HTML` | `cognigy/dsl/nodes/xapp_result.js` |
| 6 | `Go To: create_rma` | goTo | after `xApp Result` | target flow `e5a20a9c…` node `c1f54725…` |
| 7 | `HTTP Request (2)` | httpRequest | after `rma_confirm` (entry point) | POST `{MCP}/tools/create_rma`, body from FLOW_SPEC |
| 8 | `Code (4)` | code | after `HTTP Request (2)` | `cognigy/dsl/nodes/rma_confirm.js` |

`{MCP}` = `https://brewbot-production.up.railway.app`. After all adds, run the doctor → expect 22/22.

---

## Tooling

| Script | Use |
|---|---|
| `scripts/cognigy_flow_doctor.py` | read-only health check: live-vs-spec node diff, `--backend` smoke, `--probe-create` to re-confirm the platform bug. Exit 0 healthy / 2 degraded / 3 error. |
| `scripts/cognigy_repair_helper.py` | generates the ordered manual runbook + writes paste-ready node bodies to `cognigy/dsl/repair/`. |
| `scripts/cognigy_api.py` | shared REST primitives (GET/PATCH only are reliable here). |
| `scripts/cognigy_flow_spec.py` | the canonical 22-node `FLOW_SPEC` + node code constants. |

## Open question for Cognigy
`POST /chart/nodes` → `500 "Error while reading ChartData" (1003)` on every flow incl. a
fresh empty one, for both API-key and session-Bearer auth, while GET/PATCH and the editor's
collaboration WebSocket work. Looks like a trial-tier defect in the REST chart-write
service. If it's ever fixed, `python3 scripts/cognigy_flow_spec.py --config …` rebuilds the
whole flow in one shot.
