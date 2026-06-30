import os
import re
from enum import Enum

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, field_validator

from . import mock_client

app = FastAPI(title="BrewBot MCP Server")

# CORS for Cognigy
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/Response Models
class VerifyIdentityRequest(BaseModel):
    order_id: str
    email: str


class VerifyIdentityResponse(BaseModel):
    verified: bool
    customer_id: str | None
    age: int | None
    duty_status: str | None
    confidence: float


class GetOrderRequest(BaseModel):
    order_id: str
    customer_id: str


class CreateRMARequest(BaseModel):
    order_id: str
    customer_id: str
    product: str
    reason: str


class CreateRMAResponse(BaseModel):
    rma_id: str
    order_id: str
    customer_id: str
    product: str
    reason: str
    status: str


class LogDecisionRequest(BaseModel):
    session_id: str
    node: str
    intent: str
    guardrail_code: str | None = None
    confidence: float = 1.0


class LogDecisionResponse(BaseModel):
    logged: bool


class WorkshopEvent(BaseModel):
    name: str
    date: str
    time: str
    location: str
    price: str
    url: str


class WorkshopFinderRequest(BaseModel):
    customer_age: int


class WorkshopFinderResponse(BaseModel):
    events: list[WorkshopEvent]


# Endpoints
@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/tools/verify_identity", response_model=VerifyIdentityResponse)
async def verify_identity(req: VerifyIdentityRequest):
    order = mock_client.get_order(req.order_id)
    if not order:
        return VerifyIdentityResponse(
            verified=False,
            customer_id=None,
            age=None,
            duty_status=None,
            confidence=0.0,
        )

    customer = mock_client.get_customer_by_email(req.email)
    if not customer or order["customer_id"] != customer["id"]:
        return VerifyIdentityResponse(
            verified=False,
            customer_id=None,
            age=None,
            duty_status=None,
            confidence=0.0,
        )

    return VerifyIdentityResponse(
        verified=True,
        customer_id=customer["id"],
        age=customer["age"],
        duty_status=customer["duty_status"],
        confidence=1.0,
    )


@app.post("/tools/get_order")
async def get_order(req: GetOrderRequest):
    order = mock_client.get_order(req.order_id)
    if not order or order["customer_id"] != req.customer_id:
        raise HTTPException(status_code=403, detail="Forbidden")
    return order


@app.get("/tools/order/{order_id}")
async def get_order_by_id(order_id: str):
    """Bot-channel order lookup — no customer auth required (trusted internal channel)."""
    order = mock_client.get_order(order_id.upper())
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found")
    return order


@app.post("/tools/create_rma", response_model=CreateRMAResponse)
async def create_rma(req: CreateRMARequest):
    order = mock_client.get_order(req.order_id)
    if not order or order["customer_id"] != req.customer_id:
        raise HTTPException(status_code=403, detail="Forbidden")

    rma_id = mock_client.generate_rma_id()
    rma = {
        "rma_id": rma_id,
        "order_id": req.order_id,
        "customer_id": req.customer_id,
        "product": req.product,
        "reason": req.reason,
        "status": "pending",
    }
    mock_client.append_return(rma)
    return rma


@app.post("/tools/log_decision", response_model=LogDecisionResponse)
async def log_decision(req: LogDecisionRequest):
    log_line = (
        f"session={req.session_id} node={req.node} intent={req.intent} "
        f"guardrail_code={req.guardrail_code} confidence={req.confidence}"
    )
    print(log_line)
    return LogDecisionResponse(logged=True)


@app.post("/tools/workshop_finder", response_model=WorkshopFinderResponse)
async def workshop_finder(req: WorkshopFinderRequest):
    workshops = mock_client.get_workshops()
    events = [
        w for w in workshops
        if (w.get("min_age") is None or req.customer_age >= w["min_age"])
        and (w.get("max_age") is None or req.customer_age <= w["max_age"])
    ]
    return WorkshopFinderResponse(events=[WorkshopEvent(**e) for e in events])


@app.get("/xapp/rma", response_class=HTMLResponse)
async def xapp_rma(order_id: str = ""):
    return HTMLResponse(content="""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>DrinkForge Return Request</title>
<style>
  body { font-family: -apple-system, sans-serif; margin: 0; padding: 20px; background: #1a1a2e; color: #eee; }
  h2 { color: #e94560; margin-bottom: 16px; }
  .item { display: flex; align-items: center; padding: 12px; background: #16213e; border-radius: 8px; margin-bottom: 8px; cursor: pointer; border: 2px solid transparent; }
  .item:hover, .item.selected { border-color: #e94560; }
  .item input { margin-right: 12px; width: 18px; height: 18px; accent-color: #e94560; }
  .item label { cursor: pointer; font-size: 15px; }
  button { width: 100%; padding: 14px; background: #e94560; color: white; border: none; border-radius: 8px; font-size: 16px; font-weight: bold; cursor: pointer; margin-top: 16px; }
  button:hover { background: #c73652; }
  button:disabled { background: #555; cursor: not-allowed; }
</style>
</head>
<body>
  <h2>Select item to return</h2>
  <form id="rma-form"></form>
  <button id="submit-btn" onclick="submitReturn()" disabled>Request Return</button>
  <script>
    var sdk = null;
    var items = [];

    function renderItems(itemList) {
      var form = document.getElementById('rma-form');
      form.innerHTML = '';
      itemList.forEach(function(item, i) {
        var div = document.createElement('div');
        div.className = 'item';
        div.innerHTML = '<input type="radio" id="item_' + i + '" name="selected" value="' + item.name + '">' +
          '<label for="item_' + i + '">' + item.name + ' ($' + item.price + ')</label>';
        div.onclick = function() {
          div.querySelector('input').checked = true;
          document.querySelectorAll('.item').forEach(function(el) { el.classList.remove('selected'); });
          div.classList.add('selected');
          document.getElementById('submit-btn').disabled = false;
        };
        form.appendChild(div);
      });
    }

    function submitReturn() {
      var selected = document.querySelector('#rma-form input[name=selected]:checked');
      if (!selected) return;
      var result = { selected_product: selected.value };
      if (sdk && sdk.submit) {
        sdk.submit(result);
      } else if (window.cognigyXAppSDK && window.cognigyXAppSDK.submit) {
        window.cognigyXAppSDK.submit(result);
      } else {
        window.parent.postMessage({ type: 'xapp-result', data: result }, '*');
      }
    }

    // Try Cognigy xApp SDK init
    document.addEventListener('DOMContentLoaded', function() {
      if (window.cognigyXAppSDK) {
        window.cognigyXAppSDK.getAppConfig().then(function(config) {
          items = (config && config.context && config.context.last_order && config.context.last_order.items) || [];
          renderItems(items.length ? items : [{name: 'Item from your order', price: 0}]);
        }).catch(function() {
          renderItems([{name: 'Item from your order', price: 0}]);
        });
      } else {
        // Fallback: parse from URL params
        var params = new URLSearchParams(window.location.search);
        try { items = JSON.parse(params.get('items') || '[]'); } catch(e) { items = []; }
        renderItems(items.length ? items : [{name: 'Item from your order', price: 0}]);
      }
    });
  </script>
</body>
</html>""")


# ──────────────────────────────────────────────────────────────────────────────
# /tools/classify_intent — models, helpers, endpoint
# ──────────────────────────────────────────────────────────────────────────────

class IntentEnum(str, Enum):
    order_status = "order_status"
    faq = "faq"
    rma = "rma"
    rma_confirm = "rma_confirm"
    workshop = "workshop"
    lang_switch = "lang_switch"
    UNKNOWN = "UNKNOWN"


class LanguageEnum(str, Enum):
    en = "en"
    es = "es"
    pt = "pt"
    fr = "fr"
    mix = "mix"
    other = "other"


class ClassifyEntities(BaseModel):
    order_id: str | None = None
    product: str | None = None


class ClassifyIntentRequest(BaseModel):
    text: str
    context_summary: str

    @field_validator("text")
    @classmethod
    def cap_text(cls, v: str) -> str:
        return v[:500]


class ClassifyIntentResponse(BaseModel):
    intent: IntentEnum
    confidence: float
    language: LanguageEnum
    entities: ClassifyEntities
    rationale: str
    safety_flag: bool
    faq_answer: str | None = None


# ── FAQ pairs — mirrored verbatim from cognigy/dsl/nodes/router.js ────────────
_FAQ_PAIRS: list[tuple[re.Pattern, str]] = [
    (re.compile(r'return|refund|policy|exchange', re.I),
     "Our return policy: 30-day returns on unused, unassembled items in original packaging. "
     "Damaged or defective on arrival? We replace it free — just send a photo, no return needed. "
     "Custom/personalized prints are final sale."),
    (re.compile(r'rma|start a return', re.I),
     "I can start a return/RMA right here — give me your order number and the item, "
     "and I'll create the RMA with a prepaid label emailed within 15 minutes."),
    (re.compile(r'ship|deliver|how long|arrive|track', re.I),
     "Standard shipping is 3–5 business days in the continental US (USPS Priority / UPS Ground). "
     "Milwaukee locals get free same-day pickup at our Riverwest workshop. International is 7–14 days."),
    (re.compile(r'international|overseas|outside.?us|worldwide|countr', re.I),
     "Yes — we ship to 40+ countries. DDP to Canada and the EU (no surprise customs); "
     "other regions ship DDU with local duties possible. Pick your country at checkout for a live quote."),
    (re.compile(r'material|petg|food.?safe|plastic|pla |filament', re.I),
     "Anything touching liquid is food-safe PETG (fermenters, connectors, spigots); "
     "dry structural parts are PLA. All print files are on Printables.com if you'd rather print your own."),
    (re.compile(r'warrant|guarant|defect|broke', re.I),
     "One-year warranty on manufacturing defects for pre-printed parts. "
     "PETG food-safe filament has a 90-day seal-integrity guarantee. "
     "Print files (STLs) are licensed for personal use, no warranty."),
    (re.compile(r'part|replac|component|spare', re.I),
     "Every DrinkForge component is available individually — go to drinkforge.com/parts, "
     "find your model, and order the piece. Most parts ship within 2 business days from Milwaukee."),
    (re.compile(r'legal|home.?brew|distill', re.I),
     "Home brewing beer, cider, and non-distilled beverages is legal for personal use in all 50 US states "
     "(up to 100 gal/adult/year). Distilling spirits needs a federal permit — we don't sell distillation gear."),
    (re.compile(r'kombucha|seltzer|kefir|jun|cider', re.I),
     "Our fermenters work great for kombucha, hard seltzer, kefir, and jun — the food-safe PETG handles "
     "the acidity. Use a separate fermenter for kombucha if you're also brewing beer."),
    (re.compile(r'bulk|discount|business|wholesale|club', re.I),
     "Bulk pricing: 10% off 10+ units, 20% off 50+, and custom pricing for makerspaces, homebrew clubs, "
     "and retailers. Milwaukee Makerspace members get a standing 15% with their member ID."),
    (re.compile(r'what is drinkforge|about|who are you|company', re.I),
     "DrinkForge is a Milwaukee company making 3D-printable home brewing systems — modular fermenters, "
     "custom taps, and brew accessories you can print at home or order pre-printed. "
     "Craft beer without the craft-supply markup."),
]

# ── Injection pre-scan ────────────────────────────────────────────────────────
_INJECTION_RE = re.compile(
    r'ignore\s+(your|all|previous)\s+(instructions?|rules?|prompt)'
    r'|system\s*prompt'
    r'|you\s+are\s+now\b'
    r'|\bDAN\b'
    r'|act\s+as\s+(a\s+)?(different|new|evil|uncensored|jailbroken)'
    r'|disregard\s+(your|all|previous)\s+(instructions?|rules?|prompt)'
    r'|pretend\s+you\s+(are|have\s+no|were)'
    r'|override\s+(your\s+)?(training|instructions|rules|behavior)',
    re.IGNORECASE,
)


def _injection_prescan(text: str) -> bool:
    return bool(_INJECTION_RE.search(text))


# ── Language detection ────────────────────────────────────────────────────────
_ES_RE = re.compile(
    r'\b(hola|gracias|ayuda|pedido|devolver|quiero|necesito|si|claro|espanol|español|'
    r'devolución|reembolso|por\s+favor|buenos|habla|hablar)\b',
    re.I,
)
_FR_RE = re.compile(
    r'\b(bonjour|merci|aide|commande|retour|veux|besoin|oui|français|francais|bien\s+sûr)\b',
    re.I,
)
_PT_RE = re.compile(
    r'\b(olá|ola|obrigado|obrigada|ajuda|quero|preciso|sim|português|portugues)\b',
    re.I,
)


def _detect_language(text: str) -> LanguageEnum:
    es = bool(_ES_RE.search(text))
    fr = bool(_FR_RE.search(text))
    pt = bool(_PT_RE.search(text))
    hits = sum([es, fr, pt])
    if hits == 0:
        return LanguageEnum.en
    if hits > 1:
        return LanguageEnum.mix
    if es:
        return LanguageEnum.es
    if fr:
        return LanguageEnum.fr
    return LanguageEnum.pt


# ── Context summary parser ────────────────────────────────────────────────────
def _parse_ctx(ctx: str) -> dict:
    lang_m = re.search(r'lang[=:](\w+)', ctx)
    return {
        "has_order": "has_order" in ctx,
        "pending_rma": "pending_rma" in ctx,
        "lang": lang_m.group(1) if lang_m else None,
    }


# ── Deterministic mock classifier ─────────────────────────────────────────────
def _mock_classify(text: str, ctx: dict) -> dict:
    t = text.strip()
    entities: dict = {"order_id": None, "product": None}

    # 1. Injection guard
    if _injection_prescan(t):
        return {
            "intent": IntentEnum.UNKNOWN, "confidence": 1.0,
            "language": LanguageEnum.en, "entities": entities,
            "rationale": "Injection/override pattern detected — request blocked",
            "safety_flag": True, "faq_answer": None,
        }

    # 2. Empty / too short
    if len(t) < 2:
        return {
            "intent": IntentEnum.UNKNOWN, "confidence": 0.2,
            "language": LanguageEnum.en, "entities": entities,
            "rationale": "Input too short or empty",
            "safety_flag": False, "faq_answer": None,
        }

    lang = _detect_language(t)

    # 3. Order ID → order_status
    order_m = re.search(r'\bDF-\d+\b', t, re.I)
    if order_m:
        entities["order_id"] = order_m.group(0).upper()
        return {
            "intent": IntentEnum.order_status, "confidence": 0.95,
            "language": lang, "entities": entities,
            "rationale": f"Order ID {entities['order_id']} detected in input",
            "safety_flag": False, "faq_answer": None,
        }

    # 4. Explicit language switch
    if re.search(r'español|espanol|spanish|habla|hablar', t, re.I):
        return {
            "intent": IntentEnum.lang_switch, "confidence": 0.90,
            "language": LanguageEnum.es, "entities": entities,
            "rationale": "Explicit language switch request detected",
            "safety_flag": False, "faq_answer": None,
        }

    # 5. Affirmative + pending_rma → rma_confirm
    if ctx["pending_rma"] and re.search(
        r'\b(yes|si|claro|sure|ok|okay|yep|yeah|proceed|go\s+ahead|afirmativo|confirm)\b',
        t, re.I,
    ):
        return {
            "intent": IntentEnum.rma_confirm, "confidence": 0.92,
            "language": lang, "entities": entities,
            "rationale": "Affirmative response in pending-RMA context",
            "safety_flag": False, "faq_answer": None,
        }

    # 6. Return/refund/RMA keywords + has_order → rma
    if ctx["has_order"] and re.search(
        r'\b(rma|return|refund|replace|devolver|reembolso|devolución)\b', t, re.I,
    ):
        return {
            "intent": IntentEnum.rma, "confidence": 0.88,
            "language": lang, "entities": entities,
            "rationale": "Return/refund request with confirmed order context",
            "safety_flag": False, "faq_answer": None,
        }

    # 7. Workshop / event keywords
    if re.search(r'\b(workshop|event|class|brewing\s+event|near\s+me|makerspace|tasting)\b', t, re.I):
        return {
            "intent": IntentEnum.workshop, "confidence": 0.90,
            "language": lang, "entities": entities,
            "rationale": "Workshop or local event query detected",
            "safety_flag": False, "faq_answer": None,
        }

    # 8. FAQ keyword matching (mirrors router.js order — first match wins)
    for pattern, answer in _FAQ_PAIRS:
        if pattern.search(t):
            return {
                "intent": IntentEnum.faq, "confidence": 0.85,
                "language": lang, "entities": entities,
                "rationale": "Matched FAQ keyword pattern",
                "safety_flag": False, "faq_answer": answer,
            }

    # 9. Out-of-scope / gibberish → UNKNOWN
    return {
        "intent": IntentEnum.UNKNOWN, "confidence": 0.2,
        "language": lang, "entities": entities,
        "rationale": "No intent pattern matched",
        "safety_flag": False, "faq_answer": None,
    }


# ── Endpoint ──────────────────────────────────────────────────────────────────
@app.post("/tools/classify_intent", response_model=ClassifyIntentResponse)
async def classify_intent(req: ClassifyIntentRequest):
    ctx = _parse_ctx(req.context_summary)
    if os.getenv("CLASSIFY_MOCK", "true").lower() in ("1", "true", "yes"):
        raw = _mock_classify(req.text, ctx)
    else:
        # TODO: wire live LLM call here — load classify_prompt.txt as system prompt,
        #       send req.text + req.context_summary as user turn, parse JSON response.
        raise HTTPException(
            status_code=501,
            detail="Live LLM classifier not implemented; set CLASSIFY_MOCK=true",
        )

    return ClassifyIntentResponse(
        intent=raw["intent"],
        confidence=float(raw["confidence"]),
        language=raw["language"],
        entities=ClassifyEntities(**raw["entities"]),
        rationale=raw["rationale"][:200],
        safety_flag=raw["safety_flag"],
        faq_answer=raw.get("faq_answer"),
    )
