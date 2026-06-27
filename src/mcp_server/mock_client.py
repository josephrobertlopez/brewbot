import json
from pathlib import Path
from uuid import uuid4

DATA_DIR = Path(__file__).parent.parent.parent / "data" / "mock"
if not DATA_DIR.exists():
    # fallback for installed (non-editable) layout: /app/data/mock
    DATA_DIR = Path("/app/data/mock")


def _load_json(filename: str) -> list | dict:
    """Load JSON file from data/mock directory."""
    path = DATA_DIR / f"{filename}.json"
    with open(path) as f:
        return json.load(f)


def _save_json(filename: str, data: list | dict) -> None:
    """Save JSON file to data/mock directory."""
    path = DATA_DIR / f"{filename}.json"
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def get_customer(customer_id: str) -> dict | None:
    """Find customer by ID."""
    customers: list = _load_json("customers")
    return next((c for c in customers if c["id"] == customer_id), None)


def get_customer_by_email(email: str) -> dict | None:
    """Find customer by email."""
    customers: list = _load_json("customers")
    return next((c for c in customers if c["email"] == email), None)


def get_order(order_id: str) -> dict | None:
    """Find order by order_id."""
    orders: list = _load_json("orders")
    return next((o for o in orders if o["order_id"] == order_id), None)


def append_return(rma: dict) -> None:
    """Append RMA to returns.json."""
    returns: list = _load_json("returns")
    returns.append(rma)
    _save_json("returns", returns)


def generate_rma_id() -> str:
    """Generate RMA ID."""
    return f"RMA-{uuid4().hex[:8].upper()}"


def get_workshops() -> list:
    return _load_json("workshops")
