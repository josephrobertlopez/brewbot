from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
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
