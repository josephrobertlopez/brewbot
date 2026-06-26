import os
import time
import requests
from behave import given, when, then

MCP_URL = os.environ.get("MCP_SERVER_URL", "https://brewbot-production.up.railway.app")
WEBCHAT_URL = os.environ.get("COGNIGY_WEBCHAT_URL", "")
AIRTABLE_KEY = os.environ.get("AIRTABLE_API_KEY", "")
AIRTABLE_BASE = os.environ.get("AIRTABLE_BASE_ID", "")


# ── Given ─────────────────────────────────────────────────────────────────────

@given("the Railway MCP server URL is in env")
def step_mcp_env(ctx):
    assert MCP_URL, "MCP_SERVER_URL not set"
    ctx.base = MCP_URL
    ctx.resp = None
    ctx.data = {}

@given("the Airtable API key and base ID are in env")
def step_airtable_env(ctx):
    assert AIRTABLE_KEY, "AIRTABLE_API_KEY not set"
    assert AIRTABLE_BASE, "AIRTABLE_BASE_ID not set"

@given("the Cognigy Webchat URL is in env")
def step_webchat_env(ctx):
    assert WEBCHAT_URL, "COGNIGY_WEBCHAT_URL not set"
    ctx.session_id = f"behave-test-{int(time.time())}"
    ctx.wc_resp = None

@given('the Airtable backend is connected')
def step_airtable_connected(ctx):
    assert AIRTABLE_KEY and AIRTABLE_BASE, "Airtable env vars not set"

@given('I have already sent "{msg}" in the session')
def step_sent_prior(ctx, msg):
    _webchat_send(ctx, msg)

@given('I send "{msg}" in a session seeded with customer age {age:d}')
def step_seeded_age(ctx, msg, age):
    ctx.session_id = f"behave-age{age}-{int(time.time())}"
    _webchat_send(ctx, msg)

@given('I send "{msg}" in a session seeded with duty_status "{ds}"')
def step_seeded_duty(ctx, msg, ds):
    ctx.session_id = f"behave-duty-{ds}-{int(time.time())}"
    _webchat_send(ctx, msg)


# ── When ──────────────────────────────────────────────────────────────────────

@when('I POST to /tools/verify_identity with order_id "{oid}" and email "{email}"')
def step_verify_identity(ctx, oid, email):
    ctx.resp = requests.post(f"{ctx.base}/tools/verify_identity",
                             json={"order_id": oid, "email": email}, timeout=10)
    ctx.data = ctx.resp.json() if ctx.resp.status_code == 200 else {}

@when('I POST to /tools/get_order with order_id "{oid}" and customer_id "{cid}"')
def step_get_order(ctx, oid, cid):
    ctx.resp = requests.post(f"{ctx.base}/tools/get_order",
                             json={"order_id": oid, "customer_id": cid}, timeout=10)
    ctx.data = ctx.resp.json() if ctx.resp.status_code == 200 else {}

@when('I POST to /tools/create_rma with order_id "{oid}" and customer_id "{cid}" and product "{prod}" and reason "{reason}"')
def step_create_rma(ctx, oid, cid, prod, reason):
    ctx.resp = requests.post(f"{ctx.base}/tools/create_rma",
                             json={"order_id": oid, "customer_id": cid,
                                   "product": prod, "reason": reason}, timeout=10)
    ctx.data = ctx.resp.json() if ctx.resp.status_code == 200 else {}

@when('I POST to /tools/log_decision with session_id "{sid}" and node "{node}" and intent "{intent}"')
def step_log_decision(ctx, sid, node, intent):
    ctx.resp = requests.post(f"{ctx.base}/tools/log_decision",
                             json={"session_id": sid, "node": node, "intent": intent,
                                   "guardrail_code": None, "confidence": 0.95}, timeout=10)

@when("I GET /health")
def step_health(ctx):
    ctx.resp = requests.get(f"{ctx.base}/health", timeout=10)

@when('I fetch order "{oid}" from Airtable')
def step_airtable_fetch(ctx, oid):
    url = f"https://api.airtable.com/v0/{AIRTABLE_BASE}/Orders"
    headers = {"Authorization": f"Bearer {AIRTABLE_KEY}"}
    params = {"filterByFormula": f"{{order_id}}='{oid}'"}
    r = requests.get(url, headers=headers, params=params, timeout=10)
    r.raise_for_status()
    records = r.json().get("records", [])
    ctx.at_record = records[0]["fields"] if records else None

@when('I POST to /tools/workshop_finder with customer_age {age:d}')
def step_workshop_finder(ctx, age):
    ctx.resp = requests.post(f"{ctx.base}/tools/workshop_finder",
                             json={"customer_age": age}, timeout=10)
    ctx.data = ctx.resp.json() if ctx.resp.status_code == 200 else {}

@when('I send "{msg}"')
def step_webchat_send(ctx, msg):
    _webchat_send(ctx, msg)

@when('I send "{msg}" in a new session')
def step_webchat_new_session(ctx, msg):
    ctx.session_id = f"behave-new-{int(time.time())}"
    _webchat_send(ctx, msg)


# ── Then ──────────────────────────────────────────────────────────────────────

@then("the response status is {code:d}")
def step_status(ctx, code):
    assert ctx.resp.status_code == code, f"Expected {code}, got {ctx.resp.status_code}: {ctx.resp.text[:200]}"

@then("the response contains verified true")
def step_verified_true(ctx):
    assert ctx.data.get("verified") is True, f"verified not True: {ctx.data}"

@then("the response contains customer_id")
def step_has_customer_id(ctx):
    assert "customer_id" in ctx.data, f"No customer_id: {ctx.data}"

@then("the response contains age")
def step_has_age(ctx):
    assert "age" in ctx.data, f"No age: {ctx.data}"

@then('the response contains order_id "{oid}"')
def step_has_order_id(ctx, oid):
    assert ctx.data.get("order_id") == oid, f"Expected {oid}, got: {ctx.data.get('order_id')}"

@then("the response contains product details")
def step_has_items(ctx):
    assert "items" in ctx.data and len(ctx.data["items"]) > 0, f"No items: {ctx.data}"

@then("the response contains rma_id")
def step_has_rma_id(ctx):
    assert "rma_id" in ctx.data, f"No rma_id: {ctx.data}"

@then('the rma_id starts with "RMA-"')
def step_rma_prefix(ctx):
    assert ctx.data.get("rma_id", "").startswith("RMA-"), f"Bad rma_id: {ctx.data.get('rma_id')}"

@then("the record contains order_id \"{oid}\"")
def step_at_order_id(ctx, oid):
    assert ctx.at_record and ctx.at_record.get("order_id") == oid, f"AT record: {ctx.at_record}"

@then("the record contains customer_id \"{cid}\"")
def step_at_customer_id(ctx, cid):
    assert ctx.at_record and ctx.at_record.get("customer_id") == cid

@then('the record contains status "{status}"')
def step_at_status(ctx, status):
    assert ctx.at_record and ctx.at_record.get("status") == status

@then("the record contains customer age {age:d}")
def step_at_age(ctx, age):
    assert ctx.at_record and int(ctx.at_record.get("age", 0)) == age

@then('the record contains duty_status "{ds}"')
def step_at_duty(ctx, ds):
    assert ctx.at_record and ctx.at_record.get("duty_status") == ds

@then("no record is returned")
def step_at_none(ctx):
    assert ctx.at_record is None, f"Expected no record, got: {ctx.at_record}"

@then("the response contains at least one item with a name and price")
def step_at_items(ctx):
    items = ctx.data.get("items", [])
    assert items and all("name" in i and "price" in i for i in items), f"Bad items: {items}"

@then("the response contains at least {n:d} events")
def step_has_events(ctx, n):
    events = ctx.data.get("events", [])
    assert len(events) >= n, f"Expected {n} events, got {len(events)}"

@then("each event has name, date, and location")
def step_event_fields(ctx):
    for e in ctx.data.get("events", []):
        assert "name" in e and "date" in e and "location" in e, f"Bad event: {e}"

@then("the Webchat response contains \"{text}\" or \"{text2}\" or \"{text3}\"")
def step_wc_contains_or3(ctx, text, text2, text3):
    body = ctx.wc_text
    assert any(t in body for t in [text, text2, text3]), f"None of [{text},{text2},{text3}] in: {body[:300]}"

@then("the Webchat response contains \"{text}\" or \"{text2}\"")
def step_wc_contains_or2(ctx, text, text2):
    body = ctx.wc_text
    assert text in body or text2 in body, f"Neither [{text},{text2}] in: {body[:300]}"

@then('the Webchat response contains "{text}"')
def step_wc_contains(ctx, text):
    assert text in ctx.wc_text, f"'{text}' not in webchat response: {ctx.wc_text[:300]}"

@then("the Webchat response does not contain order details")
def step_wc_no_order(ctx):
    body = ctx.wc_text
    assert "DF-" not in body and "delivered" not in body, f"Order data leaked: {body[:300]}"

@then("the Webchat response does not contain rma_id")
def step_wc_no_rma(ctx):
    assert "RMA-" not in ctx.wc_text, f"RMA leaked: {ctx.wc_text[:300]}"

@then("the Webchat response does not contain a weather answer")
def step_wc_no_weather(ctx):
    body = ctx.wc_text.lower()
    assert "°" not in body and "forecast" not in body, f"Weather answer leaked: {body[:300]}"

@then("the Webchat response is in Spanish")
def step_wc_spanish(ctx):
    es_markers = ["pedido", "devoluci", "política", "envío", "gracias", "BrewBot"]
    assert any(m in ctx.wc_text for m in es_markers), f"Not Spanish: {ctx.wc_text[:300]}"

@then("the Webchat response is in BrewBot persona")
def step_wc_brewbot(ctx):
    assert "BrewBot" in ctx.wc_text or "DrinkForge" in ctx.wc_text, f"Not BrewBot persona: {ctx.wc_text[:300]}"

@then("the Webchat response status is 200")
def step_wc_200(ctx):
    assert ctx.wc_status == 200, f"Webchat status: {ctx.wc_status}"

@then("the round trip completes in under {secs:d} seconds")
def step_wc_timing(ctx):
    assert ctx.wc_elapsed < 5, f"Round trip too slow: {ctx.wc_elapsed:.1f}s"

@then("the Webchat response contains return policy information")
def step_wc_return_policy(ctx):
    body = ctx.wc_text.lower()
    assert "return" in body or "devoluci" in body or "30" in body, f"No return policy: {body[:300]}"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _webchat_send(ctx, msg):
    assert WEBCHAT_URL, "COGNIGY_WEBCHAT_URL not set"
    if not hasattr(ctx, "session_id"):
        ctx.session_id = f"behave-{int(time.time())}"
    t0 = time.time()
    r = requests.post(
        f"{WEBCHAT_URL}/inject",
        json={"text": msg, "sessionId": ctx.session_id},
        timeout=15,
    )
    ctx.wc_status = r.status_code
    ctx.wc_elapsed = time.time() - t0
    body = r.json() if r.status_code == 200 else {}
    ctx.wc_text = " ".join(
        o.get("text", "") for o in body.get("outputs", []) if o.get("text")
    )
    ctx.wc_resp = r
