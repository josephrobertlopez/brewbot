from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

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
    items_json = "[]"  # will be populated via xApp SDK context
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
