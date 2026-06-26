import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from behave import given, when, then
from starlette.testclient import TestClient
from src.mcp_server.main import app


@given('the MCP server is running')
def step_mcp_running(ctx):
    ctx.client = TestClient(app)
    ctx.resp = None
    ctx.data = None


@given('customer "{cid}" is verified')
def step_customer_verified(ctx, cid):
    ctx.verified_customer_id = cid


@when('I POST to /tools/verify_identity with order_id "{oid}" and email "{email}"')
def step_post_verify_identity(ctx, oid, email):
    ctx.resp = ctx.client.post('/tools/verify_identity', json={'order_id': oid, 'email': email})
    ctx.data = ctx.resp.json()


@when('I POST to /tools/get_order with order_id "{oid}" and customer_id "{cid}"')
def step_post_get_order(ctx, oid, cid):
    ctx.resp = ctx.client.post('/tools/get_order', json={'order_id': oid, 'customer_id': cid})
    if ctx.resp.status_code == 200:
        ctx.data = ctx.resp.json()


@when('I POST to /tools/create_rma with valid order and item details')
def step_post_create_rma(ctx):
    ctx.resp = ctx.client.post('/tools/create_rma', json={
        'order_id': 'DF-2847',
        'customer_id': 'cust-001',
        'product': 'DrinkForge Starter Kit',
        'reason': 'Customer requested return'
    })
    ctx.data = ctx.resp.json()


@when('I POST to /tools/log_decision with a valid decision payload')
def step_post_log_decision(ctx):
    ctx.resp = ctx.client.post('/tools/log_decision', json={
        'session_id': 'test-session-001',
        'node': 'guardrail',
        'intent': 'order_status',
        'guardrail_code': None,
        'confidence': 0.95
    })
    ctx.data = ctx.resp.json()


@then('the response contains verified true')
def step_verified_true(ctx):
    assert ctx.data.get('verified') is True, f"Expected verified=True, got: {ctx.data}"


@then('the response contains customer_id')
def step_has_customer_id(ctx):
    assert 'customer_id' in ctx.data, f"No customer_id in: {ctx.data}"


@then('the response contains age')
def step_has_age(ctx):
    assert 'age' in ctx.data, f"No age in: {ctx.data}"


@then('the response contains order_id "{oid}"')
def step_has_order_id(ctx, oid):
    assert ctx.data.get('order_id') == oid, f"Expected order_id={oid}, got: {ctx.data.get('order_id')}"


@then('the response contains product details')
def step_has_product_details(ctx):
    assert 'items' in ctx.data, f"No items in: {ctx.data}"


@then('the response status is {code:d}')
def step_status_code(ctx, code):
    assert ctx.resp.status_code == code, f"Expected {code}, got: {ctx.resp.status_code}"


@then('the response contains rma_id')
def step_has_rma_id(ctx):
    assert 'rma_id' in ctx.data, f"No rma_id in: {ctx.data}"
