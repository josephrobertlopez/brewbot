# BrewBot — Behind the Scenes (10-minute walkthrough)

> Companion to the 5-minute CX demo. This is the honest engineering story:
> what BrewBot is, how it's built, what's live vs. mock, the one real
> dead-end I hit and how I handled it, and what I'd do next.

**BrewBot** is a Cognigy.AI customer-service bot for the fictional
**DrinkForge** — a Milwaukee company selling 3D-printed home-brewing
equipment. The conversational layer is Cognigy.AI; the tools behind it are a
FastAPI service on Railway backed by mock data.

---

## 1. Architecture

```
                 Cognigy.AI Webchat (customer)
                            │
                            ▼
        ┌──────────────────────────────────────────┐
        │            Cognigy.AI Flow                │
        │  • intent routing + dialog                │
        │  • guardrails (age gate) as PRE-conditions│
        │  • xApp render (inline RMA form)          │
        │  • language switch (persists in session)  │
        └──────────────────────────────────────────┘
                            │ HTTP (tools)
                            ▼
        ┌──────────────────────────────────────────┐
        │        FastAPI service on Railway         │
        │  /tools/order            (order lookup)   │
        │  /tools/create_rma       (RMA + label)    │
        │  /tools/workshop_finder  (age-filtered)   │
        │  /xapp/rma               (xApp HTML)      │
        │  /health                 (warm-up)        │
        └──────────────────────────────────────────┘
                            │
                            ▼
                     Mock JSON data
              (orders, customers, FAQ, workshops)
```

**Key integration contracts** (the Cognigy gotchas worth naming):

| Contract | Detail |
|---|---|
| HTTP response shape | Cognigy wraps responses as `{result: body, statusCode: 200}` — flow logic always reads `.result`. |
| xApp submit | The form submit arrives as a **new flow turn** at `input.data._cognigy._app.payload`. The router checks for that payload first. |
| xApp render | Inline overlay in the chat — no redirect, no new tab. |
| Guardrails | Implemented as **pre-conditions** in the flow: the age gate fires before any order data is surfaced, so nothing leaks. |

---

## 2. The Six Features — How Each Is Met (mock vs. live, honestly)

| # | Feature | Trigger (verified) | Result | Status |
|---|---|---|---|---|
| 1 | FAQ | `what is your return policy?` | 30-day returns answer | **Mock, deterministic** — keyword FAQ over mock data, fail-closed by design |
| 2 | Order status | `DF-2847` | delivered — 3D-Printed Fermentation Kit $149.99 + Auto-Siphon Kit $39.99, **total $189.98** | **LIVE** — HTTP call to Railway `/tools/order` |
| 3 | RMA via xApp | `I want to return the Auto-Siphon Kit` → select → Request Return | **RMA-A98C0249**, prepaid label in 15 min | **LIVE** — native xApp form + `/tools/create_rma` |
| 4 | Language switch | `¿hablas español?` | Real Spanish reply, and it **persists** across later turns | **LIVE** — verified by a later RMA confirmation also returning in Spanish |
| 5 | Guardrail / age gate | `DF-1203` (Alex, age 19) | "DrinkForge brewing equipment is for adults 21+…" + Milwaukee Makerspace teen-workshop redirect | **LIVE** — age-aware refusal + helpful redirect, no data leaked |
| 6 | Workshop finder | `any brewing events?` | Age-appropriate Milwaukee events | **Endpoint live + age-filter verified; bot answers via mock** — live HTTP-node wiring is the next step |

**On feature 6, the honest version:** the `/tools/workshop_finder` endpoint is
deployed and I verified the age filter at the API level — age 25 returns 2
adult events, age 19 returns teen-only, age 13 returns none. The bot currently
answers from mock data; the live HTTP-node wiring in the flow is pending. I'd
rather say that plainly than imply it's fully wired.

---

## 3. Adversarial Falsifier Discipline (the strongest part)

I didn't trust "no error in the Cognigy test panel." The test panel passing is
not the same as the customer surface working. So I **re-falsified every feature
on the actual webchat surface** — the same widget the customer uses.

That discipline caught real gaps:

- **Spanish persistence** — looked fine in the panel; only proven once I tested
  a follow-up turn on the live widget and confirmed it stayed in Spanish.
- **The age-gate guardrail** — needed to be verified on the real surface to
  confirm no order data leaked before the refusal.
- **The xApp submit path** — the form rendered, but the submit round-trip
  (payload → router → backend → RMA) was unproven until tested end-to-end on
  the widget.

All three were unproven until tested for real; testing surfaced the gaps, and I
fixed them. The principle: **the surface the customer touches is the only
surface that counts.**

---

## 4. The Knowledge-AI Dead-End (graceful degradation, with judgment)

This is the most honest part of the build, and I think the most useful to talk
through.

**The plan:** semantic FAQ via Cognigy Knowledge AI (KAI) — meaning-based
search over DrinkForge policy content, not keyword matching.

**The wall:** the Cognigy trial's KAI vector index is **permanently locked to
the original embedding dimension** — nomic, 768-dim. You cannot change it after
the project is initialized.

**What I tried (a real fix, not a shrug):** I built a full **AWS Bedrock
cloud-RAG path** — Titan embeddings, a scoped IAM user, and a Cognigy
connection. Ingestion worked. But queries hit the **768 project-level lock**.

**How I proved it was a hard wall, not my mistake:**
- `aws bedrock list-foundation-models` confirms **no Bedrock model emits 768**
  dimensions — the options are 256 / 384 / 512 / 1024 / 1536 / 3072.
- Deleting and recreating the knowledge stores **did not reset** the
  project-level dimension lock.

**The decision:** ship a **deterministic, fail-closed keyword FAQ** over mock
data for demo reliability. In a real (non-trial) project, I'd re-initialize KAI
with cloud embeddings from the start, where the dimension is chosen up front.

This is a reliability-over-flash call: a demo FAQ that always returns the right
answer beats a semantic FAQ that fails because of a trial-account constraint I
can't change. I can walk through the entire investigation if asked.

---

## 5. Credential Hygiene

- AWS secret and Cognigy credentials are handled via **rbw (BitWarden CLI)** and
  silent prompts.
- **No credential** was pasted into shell history, logs, or the model context.
- Nothing sensitive is in git history.

---

## 6. CI/CD

- The FastAPI backend is **configured to auto-deploy to Railway on push to main**
  (GitHub Actions → `railway up`). In this build I've deployed via `railway up`
  directly and curl-verified each time — the push-triggered path is wired but I'd
  call it "configured, manually exercised," not "battle-tested in CI."
- After each deploy, the backend is **curl-verified** (`/health` + a
  `/tools/order` smoke check) before the demo.
- Cold-start note: Railway free tier sleeps — I warm `/health` a couple of
  minutes before the demo.

---

## 7. What I'd Do Next / Known Gaps

| Gap | Plan |
|---|---|
| Workshop finder not live-wired | Wire the flow's HTTP node to `/tools/workshop_finder` so the bot answers from the live, age-filtered endpoint instead of mock data. |
| Semantic FAQ | Stand up KAI with cloud embeddings in a real (non-trial) project where the embedding dimension is set at init — the dimension lock is trial-only. |
| Spanish FAQ content | Add Spanish knowledge content so FAQ answers (not just dialog) come back natively in Spanish. |

**Summary:** the parts that needed to be reliable for a customer (order lookup,
RMA, age-gate, language switch) are live and surface-verified. The FAQ is
deliberately deterministic for the demo. The one ambitious path — semantic
search — hit a real trial constraint that I diagnosed to ground truth and
handled with a graceful fallback. Honest gaps, clear path forward.
