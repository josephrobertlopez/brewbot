"""Step definitions for xapp_node.feature — RED until xApp is implemented."""
from behave import given, when, then


@given('order {order_id} is resolved with items "{item1}" and "{item2}"')
def step_order_resolved_with_items(context, order_id, item1, item2):
    import requests, os
    url = os.environ.get("MCP_SERVER_URL", "https://brewbot-production.up.railway.app")
    resp = requests.get(f"{url}/tools/order/{order_id}", timeout=10)
    assert resp.status_code == 200, f"Order lookup failed: {resp.status_code}"
    order = resp.json()
    names = [i["name"] for i in order.get("items", [])]
    assert item1 in names, f"{item1} not in order items: {names}"
    assert item2 in names, f"{item2} not in order items: {names}"
    context.resolved_order = order


@given('the xApp form is shown with order {order_id} items')
def step_xapp_form_shown(context, order_id):
    import requests, os
    url = os.environ.get("MCP_SERVER_URL", "https://brewbot-production.up.railway.app")
    resp = requests.get(f"{url}/tools/order/{order_id}", timeout=10)
    assert resp.status_code == 200
    context.resolved_order = resp.json()
    context.xapp_shown = True


@given('lang_pref is "{lang}" and order {order_id} is resolved')
def step_lang_pref_and_order(context, lang, order_id):
    import requests, os
    url = os.environ.get("MCP_SERVER_URL", "https://brewbot-production.up.railway.app")
    resp = requests.get(f"{url}/tools/order/{order_id}", timeout=10)
    assert resp.status_code == 200
    context.resolved_order = resp.json()
    context.lang_pref = lang


@given('order {order_id} is resolved (Torres, active duty)')
def step_order_torres_resolved(context, order_id):
    import requests, os
    url = os.environ.get("MCP_SERVER_URL", "https://brewbot-production.up.railway.app")
    resp = requests.get(f"{url}/tools/order/{order_id}", timeout=10)
    assert resp.status_code == 200
    order = resp.json()
    assert order.get("customer", {}).get("duty_status") == "active", "Expected active duty"
    context.resolved_order = order


@given('no order has been resolved in the session')
def step_no_order_resolved(context):
    context.resolved_order = None


@when('the user triggers the RMA intent')
def step_user_triggers_rma(context):
    # Placeholder — xApp Cognigy node not yet built
    raise NotImplementedError("xApp node not implemented — RED")


@when('the user selects "{product}" and submits')
def step_user_selects_and_submits(context, product):
    context.selected_product = product
    raise NotImplementedError("xApp submission not implemented — RED")


@when('the user submits the xApp RMA form')
def step_user_submits_xapp(context):
    raise NotImplementedError("xApp submission not implemented — RED")


@when('the user types "I want to return something"')
def step_user_types_return(context):
    context.user_input = "I want to return something"
    raise NotImplementedError("xApp guard not implemented — RED")


@then('the Cognigy xApp form is shown')
def step_xapp_form_shown_assertion(context):
    raise NotImplementedError("xApp node not implemented — RED")


@then('the form contains selectable choices for each purchased item')
def step_form_has_choices(context):
    raise NotImplementedError("xApp node not implemented — RED")


@then('Railway POST /tools/create_rma is called with the selected product')
def step_railway_create_rma_called(context):
    import requests, os
    url = os.environ.get("MCP_SERVER_URL", "https://brewbot-production.up.railway.app")
    order = context.resolved_order
    payload = {
        "order_id": order["order_id"],
        "customer_id": order["customer_id"],
        "product": context.selected_product,
        "reason": "Customer return request",
    }
    resp = requests.post(f"{url}/tools/create_rma", json=payload, timeout=10)
    assert resp.status_code == 200, f"create_rma failed: {resp.status_code} {resp.text}"
    context.rma_response = resp.json()


@then('the response contains a real rma_id (not Math.random)')
def step_real_rma_id(context):
    rma = context.rma_response
    assert "rma_id" in rma, f"No rma_id in response: {rma}"
    assert rma["rma_id"].startswith("RMA-"), f"Unexpected rma_id format: {rma['rma_id']}"


@then('the confirmation message is in Spanish')
def step_confirmation_in_spanish(context):
    raise NotImplementedError("Spanish xApp confirmation not implemented — RED")


@then('includes the real rma_id from Railway')
def step_includes_real_rma_id(context):
    raise NotImplementedError("xApp RMA confirmation not implemented — RED")


@then('the duty-status message is shown')
def step_duty_status_message(context):
    order = context.resolved_order
    assert order.get("customer", {}).get("duty_status") == "active"


@then('the xApp form is NOT opened')
def step_xapp_not_opened(context):
    assert not getattr(context, "xapp_shown", False), "xApp was shown but should not have been"


@then('the bot asks for an order number first')
def step_bot_asks_for_order(context):
    raise NotImplementedError("Guard-before-xApp not implemented — RED")
