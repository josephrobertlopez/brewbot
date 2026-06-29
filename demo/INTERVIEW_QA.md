# BrewBot — Interview Q&A

> Prep for the Cognigy Field Demo Engineer interview (also fits AI Engineer
> roles, e.g. Direct Supply). Answers are grounded in the real BrewBot build,
> tight (3-6 sentences), STAR-ish where it helps, and **honest about mock vs.
> live**. Never overclaim — the credibility is in the falsifier discipline and
> the dimension-lock story, not in pretending everything is wired.

**One-line project framing:** BrewBot is a Cognigy.AI customer-service bot for
the fictional *DrinkForge* (Milwaukee, 3D-printed home-brewing gear), backed by
a FastAPI service on Railway. Six features, surface-verified on the real
webchat: FAQ, order status, RMA via native xApp, Spanish language switch,
age-gate guardrail, and a workshop finder.

---

## Theme 1 — Project & Motivation

### Q: Why did you build this? Walk me through it.
I wanted a Cognigy build that exercises the real platform surface, not a toy
flow — so DrinkForge is a plausible small e-commerce brand and BrewBot is its
24/7 support agent. The 5-minute demo runs greeting → FAQ → live order lookup →
a native xApp return flow that mints a real RMA → a mid-conversation Spanish
switch that persists → an age-gate guardrail → a workshop finder. The
conversational layer is Cognigy.AI; the tools behind it are a FastAPI service
on Railway over mock JSON data. The thing I'm proudest of isn't any single
feature — it's that I re-verified every one of them on the actual customer
webchat, and I can tell you exactly what's live versus mock without flinching.

### Q: What's live versus mock? Be specific.
LIVE: order status (`DF-2847` → delivered, total $189.98, real HTTP call to
`/tools/order`), RMA (native xApp form → `/tools/create_rma` → `RMA-A98C0249`,
generated server-side not canned), Spanish (real reply, persists across later
turns), the age-gate guardrail (`DF-1203`, age 19 → 21+ refusal + teen redirect,
no order data leaked), and the workshop finder (`any brewing events?` → live HTTP
call to `/tools/workshop_finder`, three Milwaukee events, verified on webchat
2026-06-28). MOCK by design: the FAQ is a deterministic keyword lookup over mock
knowledge data — a reliability-over-flash call given the KAI dimension lock.

### Q: Who's the user and what problem does this solve?
The end user is a DrinkForge customer who wants a return, an order status, or a
policy answer without waiting for a human. The business problem is deflection
with safety rails — handle the routine 80% reliably, gate anything
age-sensitive, and hand off cleanly. For a company like Direct Supply, the same
shape applies: deflect routine account/order questions, keep a hard guardrail
on anything regulated, and keep the integration boundary honest.

---

## Theme 2 — Cognigy Platform

### Q: Why Cognigy? What did you like, and what felt limiting?
Liked: the flow editor makes intent routing and dialog state legible, xApps let
you render a real inline form without leaving the chat, and the HTTP Request
node makes backend integration straightforward. Limiting: a few sharp edges you
only find by hitting them — Code nodes can't `await` (you must use the HTTP
Request node for async calls), HTTP responses come back wrapped as
`{result, statusCode}` so flow logic always reads `.result`, and the trial's
Knowledge AI vector index is permanently dimension-locked (more on that below).
None of these are dealbreakers; they're the kind of platform-specific knowledge
that makes the difference between a demo that works and one that breaks live.

### Q: What were the biggest Cognigy "gotchas"?
Three I'd name. (1) The xApp submit doesn't return inline — it arrives as a
**new flow turn** at `input.data._cognigy._app.payload`, so the router has to
check for that payload first or the return silently does nothing. (2) HTTP
responses are wrapped `{result, statusCode}` — early on I read the body
directly and got nulls until I went through `.result`. (3) Webchat v3 can't be
iframed because of CSP, which matters for how you embed or demo it — I open it
in a popup/new tab rather than embedding. Each of these cost me real debugging
time, which is exactly why I remember them.

### Q: Explain the xApp and the submit payload path.
When the customer asks to return an item, the flow renders an xApp — a native
inline form with product radio buttons, no redirect. The customer selects a
product and clicks Request Return. The submit does **not** come back as a
function return; Cognigy delivers it as a fresh turn into the flow, with the
form data at `input.data._cognigy._app.payload`. So my router's first check is
"is there an app payload?" — if yes, it routes to the RMA backend call; if no,
it does normal intent matching. That backend call (`/tools/create_rma`) mints
the RMA ID live. I only trusted this once I'd run the full round-trip on the
real widget, because the form rendering and the submit round-trip are two
different things to prove.

---

## Theme 3 — Guardrails & Safety

### Q: How do the guardrails work, and why pre-conditions?
The age gate is implemented as a **pre-condition in the flow** — it fires
*before* any order data is surfaced. When `DF-1203` (Alex, age 19) comes in,
the flow checks age first; because it's under 21 it returns the refusal
("DrinkForge brewing equipment is for adults 21+") plus a helpful redirect to
Milwaukee Makerspace teen workshops — and critically, **no order detail leaks**.
The reason it's a pre-condition and not a post-filter is leak prevention: if you
fetch and render the data first and then try to redact, you've already built the
unsafe path and you're one bug away from leaking it. Gating before the fetch
means the unsafe data never enters the response in the first place.

### Q: How did you verify the guardrail actually holds?
I tested it on the live webchat, not just the test panel, and specifically
looked for whether any order data appeared before the refusal — it didn't. The
falsifier here is "does sensitive data ever render for an under-age customer,"
and the only way to answer it honestly is to drive the real surface and watch.
That's the discipline: the guardrail isn't "done" because the happy path looks
right; it's done when I've actively tried to make it leak and it doesn't.

---

## Theme 4 — FAQ & Knowledge AI (the dimension-lock story)

### Q: Is the FAQ semantic search? If not, why not?
No — it's a deterministic keyword FAQ over mock knowledge data, fail-closed by
design, and that was a deliberate call. I originally planned semantic FAQ via
Cognigy Knowledge AI, but the trial's KAI vector index is **permanently locked
to its original embedding dimension** — nomic, 768-dim — and you can't change it
after the project is initialized. So for the demo I shipped the deterministic
path because a FAQ that always returns the right answer beats a semantic one
that fails on a trial-account constraint I can't control. It's a
reliability-over-flash decision, and I can walk through the whole investigation.

### Q: How did you prove the dimension lock was a real wall and not your mistake?
I built a full **AWS Bedrock cloud-RAG path** to test it — Titan embeddings, a
scoped IAM user, and a Cognigy connection. Ingestion worked end to end, but
queries hit the 768 project-level lock. Two things confirmed it was a hard wall:
`aws bedrock list-foundation-models` shows **no Bedrock model emits 768
dimensions** (the options are 256 / 384 / 512 / 1024 / 1536 / 3072), and
deleting and recreating the knowledge stores **did not reset** the project-level
dimension. So it's not a config I missed — it's a trial constraint fixed at
project init. Building the Bedrock path to prove it was worth it, because now I
can say "I diagnosed this to ground truth" instead of "it didn't work."

### Q: How would you scale the FAQ to real semantic search in production?
In a real (non-trial) project, KAI lets you choose the embedding dimension at
initialization — so I'd stand up Knowledge AI with cloud embeddings from the
start, matching a dimension a real model emits (e.g. Titan at 1024). The
ingestion pipeline I built for Bedrock already proves the content side works; in
production it's a clean path because the dimension is chosen up front rather
than inherited from a locked trial default. I'd keep the deterministic keyword
FAQ as a fail-closed fallback for high-stakes policy answers, so semantic search
augments rather than replaces the guaranteed-correct path.

---

## Theme 5 — Integration & Reliability

### Q: How did you wire the workshop finder end to end?
The endpoint (`/tools/workshop_finder`) was already deployed and age-filter
verified via curl (age 25 → 2 adult events, age 19 → teen-only, age 13 → none).
Wiring it meant: (1) creating an HTTP Request node in the Cognigy flow pointed at
the Railway endpoint, (2) adding a Code node to format the response, (3)
establishing the `next` chain from the Switch case node through HTTP to Code. The
tricky part was Cognigy's node relation model — the `moveChartNode` API operates
on `children[]` arrays, not `next` pointers. The only way to set a `next` link via
API is cut+paste: cut the node, paste it onto the target, and Cognigy creates the
`next` relationship. Once wired, the Code node reads
`context.workshop_response.result.events` (the success envelope is
`{length:1, result: body}`, not the body directly). Verified on live webchat
2026-06-28 — bot returned three Milwaukee events from the live API.

### Q: How do you handle a 3rd-party API timeout or failure?
The principle is fail-closed and never leave the customer hanging. On the flow
side, the HTTP node has a timeout and an error path; on a non-200 or timeout the
flow routes to a graceful fallback message rather than rendering a half-broken
turn. For the guardrail specifically, "fail" means deny — if I can't confirm the
customer is 21+, I don't surface the gated content. And operationally, because
Railway's free tier sleeps, I warm `/health` a couple of minutes before any
demo so the first real call isn't paying the cold-start cost.

### Q: How do you keep credentials safe?
AWS and Cognigy credentials go through **rbw (the BitWarden CLI)** with silent
prompts. No credential is ever pasted into shell history, logs, or the model
context, and nothing sensitive is in git history. The discipline matters more in
a demo than people think — it's the difference between a recoverable mistake and
a credential you have to rotate live.

---

## Theme 6 — Quality, Testing & Multilingual

### Q: What's your QA approach? How did you test this?
Adversarial falsifier discipline: I don't trust "no error in the Cognigy test
panel," because the test panel passing is not the same as the customer surface
working. So I **re-falsified every feature on the actual webchat** — the same
widget the customer uses. That caught real gaps: Spanish *persistence* looked
fine in the panel but was only proven once I tested a follow-up turn live; the
age-gate had to be checked on the real surface to confirm no leak; and the xApp
submit round-trip was unproven until I ran it end to end. The principle is the
surface the customer touches is the only surface that counts. There's also a CI
config (`ci.yml`) for the `@contract` backend tests — verified locally, not yet
run in GitHub Actions, and I'd say it that way.

### Q: What's your multilingual approach, and what are its limits?
The Spanish switch is real and it persists — once the customer switches mid-
conversation, later turns (including an RMA confirmation) stay in Spanish, which
I verified on the live widget. The honest limit: the *dialog* is multilingual,
but the *FAQ knowledge content* is English. So a Spanish-speaking customer gets
Spanish conversation but FAQ answers are still drawn from English source
content. The fix is adding Spanish knowledge content so FAQ answers come back
natively in Spanish too — I scoped it but didn't build it, so I don't claim the
content layer is multilingual.

---

## Theme 7 — Reflection & Production

### Q: What was the hardest part? What would you do differently?
The hardest part was the Knowledge AI dimension lock, because it looked like my
mistake for a while — and the temptation is to either quietly swap to keyword
FAQ and not mention it, or to keep grinding on a wall. I did neither: I built the
Bedrock path far enough to prove it was a hard trial constraint, *then* made the
reliability call. What I'd do differently: check the KAI dimension constraint
*before* investing in the trial project, so I'd choose the embedding dimension
at init. The lesson generalizes — find the platform's fixed-at-init constraints
early, because they're the ones you can't refactor your way out of.

### Q: How would you take this to production?
Four moves. (1) Wire the workshop finder to its live HTTP node so nothing
answers from mock. (2) Stand up semantic FAQ via KAI with cloud embeddings in a
real project where the dimension is set at init, keeping the deterministic FAQ
as a fail-closed fallback. (3) Add Spanish knowledge content so the FAQ is
multilingual end to end. (4) Move CI from "verified locally" to actually running
in GitHub Actions, gated on the `@contract` tests, with the push-triggered
Railway deploy battle-tested rather than manually exercised. The backend swaps
from mock JSON to real systems behind the same tool contracts, so the flow
doesn't change.

### Q: Why are you a fit for a Field Demo Engineer / AI Engineer role?
A field demo engineer has to build something real, show it convincingly, and
answer hard questions without overclaiming — and that's exactly the muscle this
project exercised. I can demo the live flow in five minutes, I can go a level
deeper into the architecture and the gotchas, and when something is mock or
partial I say so. The dimension-lock story is the proof point: I hit a wall,
diagnosed it to ground truth, made a judgment call, and can defend every part of
it. That honest-under-questioning posture is what earns customer trust in a
field role.
