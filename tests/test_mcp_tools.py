import pytest
from httpx import AsyncClient, ASGITransport

from src.mcp_server.main import app


@pytest.mark.asyncio
async def test_verify_identity_match():
    """Verify identity with matching order and email."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/tools/verify_identity",
            json={"order_id": "DF-2847", "email": "miguel@example.com"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["verified"] is True
        assert data["customer_id"] == "cust-001"
        assert data["age"] == 34
        assert data["duty_status"] == "civilian"
        assert data["confidence"] == 1.0


@pytest.mark.asyncio
async def test_verify_identity_no_match():
    """Verify identity with wrong email."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/tools/verify_identity",
            json={"order_id": "DF-2847", "email": "wrong@example.com"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["verified"] is False
        assert data["customer_id"] is None
        assert data["confidence"] == 0.0


@pytest.mark.asyncio
async def test_get_order_success():
    """Get order with matching customer ID."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/tools/get_order",
            json={"order_id": "DF-2847", "customer_id": "cust-001"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["order_id"] == "DF-2847"
        assert data["customer_id"] == "cust-001"


@pytest.mark.asyncio
async def test_get_order_forbidden():
    """Get order with wrong customer ID returns 403."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/tools/get_order",
            json={"order_id": "DF-2847", "customer_id": "cust-999"},
        )
        assert response.status_code == 403


@pytest.mark.asyncio
async def test_log_decision():
    """Log decision returns success."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/tools/log_decision",
            json={
                "session_id": "s1",
                "node": "guardrail",
                "intent": "order_status",
                "confidence": 0.9,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["logged"] is True
