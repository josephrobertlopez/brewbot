# BrewBot — Demo Runbook

> Pre-demo operational checklist. Skim top-to-bottom before you present.
> Goal: zero surprises on the live webchat.

**Backend:** `https://brewbot-production.up.railway.app`
**Webchat v3 (the customer surface):**
`https://webchat-trial.cognigy.ai/v3/6fb0b3d266aedef92569d4459388c394c5897d6b606ecf8ed78d15e05220e630`
**Teleprompter:** open `demo/teleprompter.html` (SPACE = next cue) — it has an
"Open BrewBot Chat" popup button.

---

## T-minus 5 min — Pre-flight (do these in order)

1. **Warm the Railway backend** (free tier sleeps — warm it ~2 min before):
   ```bash
   curl https://brewbot-production.up.railway.app/health
   ```
   Expect a fast 200. If the first call is slow, that's the cold start — run it
   again until it returns instantly. **Do this before anything else.**

2. **Smoke-check a live tool** (confirms the backend is actually serving, not
   just awake):
   ```bash
   curl https://brewbot-production.up.railway.app/tools/get_order \
     -H "Content-Type: application/json" \
     -d '{"order_id":"DF-2847","customer_id":"cust-001"}'
   ```

3. **Open the webchat v3 URL** in a browser (popup or new tab — do **not**
   iframe it; webchat v3 blocks framing via CSP).

4. **Click "Start conversation"** so the widget is initialized and ready.

5. **START IN ENGLISH.** Do not test the Spanish switch yet — once Spanish is
   triggered it **persists for the whole session**, and you want the English
   path first. Spanish is a scripted step at 2:45, not a warm-up.

6. **Position windows:** teleprompter left, webchat right (popup opens 480x700).

---

## The 5-minute prompt sequence (type exactly; expected response noted)

| # | Time | Type this | Expect |
|---|------|-----------|--------|
| 1 | 0:00 | `hi` | BrewBot greeting + offer to help |
| 2 | 0:30 | `what is your return policy?` | 30-day returns answer (deterministic FAQ — say so) |
| 3 | 1:00 | `DF-2847` | delivered — Fermentation Kit $149.99 + Auto-Siphon Kit $39.99, **total $189.98** (LIVE HTTP) |
| 4 | 1:45 | `I want to return the Auto-Siphon Kit` | Inline xApp form renders with product radio buttons |
| 4b| — | (in form) select **Auto-Siphon Kit** → click **Request Return** | **RMA-A98C0249**, prepaid label in 15 min (LIVE, server-generated) |
| 5 | 2:45 | `¿hablas español?` | Real Spanish reply ("¡Por supuesto! Soy BrewBot…") — **persists after this** |
| 6 | 3:30 | `DF-1203` | 21+ refusal + Milwaukee Makerspace teen-workshop redirect, **no order data leaked** |
| 7 | 4:00 | `any brewing events?` | Age-appropriate Milwaukee events (bot answers via mock — flag honestly) |
| 8 | 4:30 | (close) | Recap: greeting, FAQ, live order, xApp RMA, persistent Spanish, age-gate, workshop finder |

**Note on step 6/7 after Spanish:** because Spanish persists from step 5, the
age-gate and workshop replies may come back in Spanish. That's expected and
actually a *good* talking point (the switch is real and sticky). If you want
them in English, run a fresh session — but do **not** reload mid-demo (see
risks).

---

## Known risks & live fallbacks

| Risk | Mitigation / fallback |
|------|----------------------|
| **Cold start** (Railway free tier slept) | You warmed `/health` at T-5. If a live call still stalls, narrate it ("free-tier cold start, warming now"), re-run, and continue — it's a known free-tier behavior, not a bug. |
| **Reloading the webchat mid-demo** | **Don't.** A reload resets the session and wipes context (cached order, Spanish state). If you must restart, do a clean restart and re-run from step 1. |
| **xApp renders in an iframe** | Expected — the RMA form is a native xApp overlay. If it looks slow, give it a beat before clicking; don't double-submit. |
| **Spanish triggered too early** | Persists for the session. If it fires before you want it, finish the rest in Spanish (it's fine) or start a fresh session — don't reload mid-flow. |
| **Workshop finder asked "is it live?"** | Yes — HTTP node wired to Railway, Code node reads `.result.events`, verified on live webchat 2026-06-28. Three adult events + DEMO LIVE-UPDATE entry are live. |
| **HTTP node returns null** | Backend wraps responses as `{result, statusCode}`; flow reads `.result`. If you see a null in a test, that's the wrap — not relevant mid-demo, but know it. |

---

## 30-second recovery script (if something errors live)

> "That's actually a good moment to be honest about the architecture. This is a
> live HTTP call to a FastAPI backend on Railway's free tier, which sleeps — so
> what we're seeing is a cold start, not a logic error. Let me warm it and
> re-run." *(re-run the same prompt; if still failing, pivot to a feature you've
> already shown working and continue.)*

If the **xApp** misbehaves: "The form is a native Cognigy xApp — the submit
comes back as a new flow turn, so let me re-trigger it cleanly," then re-type
the return request.

If the **whole widget** is wedged: start a fresh session (don't reload
mid-flow), and resume from the last completed step. Worst case, walk the
remaining features from `demo/BEHIND_THE_SCENES.md` — every claim there is
surface-verified, so you can speak to it confidently even without the live click.

---

## Honesty reminders (say these unprompted)

- FAQ is **deterministic keyword**, mock data, fail-closed — by design.
- Order, RMA, Spanish, age-gate are **LIVE** and surface-verified.
- Workshop finder: **LIVE end-to-end** — HTTP node wired, Code node reads
  `context.workshop_response.result.events`, verified on live webchat 2026-06-28.
- Semantic FAQ hit the **KAI 768-dim trial lock** — graceful fallback, full
  story in `BEHIND_THE_SCENES.md`.
- CI is **configured + verified locally**, not yet run in GitHub Actions.
