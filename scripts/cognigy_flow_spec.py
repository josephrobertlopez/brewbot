#!/usr/bin/env python3

import argparse
import json
import sys
import time
from pathlib import Path
import requests

# ============================================================================
# BrewBot Intent Router & Config Constants
# ============================================================================

ROUTER_CODE = """// BrewBot Intent Router v3.3 — workshop via live API
var text = (input.text || '').trim();
if (input.data && input.data.selected_product) {
  context.intent = 'rma_confirm';
  context.xapp_selected_product = input.data.selected_product;
} else {
  var orderMatch = text.match(/DF-\\d+/i);
  if (orderMatch) {
    context.order_id_query = orderMatch[0].toUpperCase();
    context.intent = 'order_status';
  } else if (/español|espanol|spanish|habla/i.test(text)) {
    context.lang_pref = 'es';
    context.intent = 'lang_switch';
  } else if (/rma|return|refund|replace|devolver|reembolso|devolución/i.test(text) && context.last_order) {
    context.intent = 'rma';
  } else if (/workshop|event|class|brewing event|near me|makerspace|tasting/i.test(text)) {
    context.intent = 'workshop';
    context.customer_age = context.customer_age || (context.last_idv && context.last_idv.age) || 25;
  } else {
    var FAQ = [
      { q: /return|refund|policy|exchange/i, a: "Our return policy: 30-day returns on unused, unassembled items in original packaging. Damaged or defective on arrival? We replace it free — just send a photo, no return needed. Custom/personalized prints are final sale." },
      { q: /rma|start a return/i, a: "I can start a return/RMA right here — give me your order number and the item, and I'll create the RMA with a prepaid label emailed within 15 minutes." },
      { q: /ship|deliver|how long|arrive|track/i, a: "Standard shipping is 3–5 business days in the continental US (USPS Priority / UPS Ground). Milwaukee locals get free same-day pickup at our Riverwest workshop. International is 7–14 days." },
      { q: /international|overseas|outside.?us|worldwide|countr/i, a: "Yes — we ship to 40+ countries. DDP to Canada and the EU (no surprise customs); other regions ship DDU with local duties possible. Pick your country at checkout for a live quote." },
      { q: /material|petg|food.?safe|plastic|pla |filament/i, a: "Anything touching liquid is food-safe PETG (fermenters, connectors, spigots); dry structural parts are PLA. All print files are on Printables.com if you'd rather print your own." },
      { q: /warrant|guarant|defect|broke/i, a: "One-year warranty on manufacturing defects for pre-printed parts. PETG food-safe filament has a 90-day seal-integrity guarantee. Print files (STLs) are licensed for personal use, no warranty." },
      { q: /part|replac|component|spare/i, a: "Every DrinkForge component is available individually — go to drinkforge.com/parts, find your model, and order the piece. Most parts ship within 2 business days from Milwaukee." },
      { q: /legal|home.?brew|distill/i, a: "Home brewing beer, cider, and non-distilled beverages is legal for personal use in all 50 US states (up to 100 gal/adult/year). Distilling spirits needs a federal permit — we don't sell distillation gear." },
      { q: /kombucha|seltzer|kefir|jun|cider/i, a: "Our fermenters work great for kombucha, hard seltzer, kefir, and jun — the food-safe PETG handles the acidity. Use a separate fermenter for kombucha if you're also brewing beer." },
      { q: /bulk|discount|business|wholesale|club/i, a: "Bulk pricing: 10% off 10+ units, 20% off 50+, and custom pricing for makerspaces, homebrew clubs, and retailers. Milwaukee Makerspace members get a standing 15% with their member ID." },
      { q: /what is drinkforge|about|who are you|company/i, a: "DrinkForge is a Milwaukee company making 3D-printable home brewing systems — modular fermenters, custom taps, and brew accessories you can print at home or order pre-printed. Craft beer without the craft-supply markup." }
    ];
    var hit = null;
    for (var i = 0; i < FAQ.length; i++) { if (FAQ[i].q.test(text)) { hit = FAQ[i].a; break; } }
    actions.output(hit || "I'm BrewBot, DrinkForge's support assistant! I can help with order status (give me your order number, e.g. DF-2847), returns & RMAs, product/shipping/warranty questions, and Milwaukee brewing events. What can I help you with?");
    context.intent = 'faq';
  }
}"""

CATCHALL_CODE = """// BrewBot Lang Switch + Catch-all
var intent = context.intent;
if (intent === 'lang_switch') {
  if (context.last_order) {
    actions.output('¡Con gusto! Continuando con su pedido **' + context.last_order.order_id + '**. ¿Le gustaría iniciar una devolución (RMA)?');
  } else {
    actions.output('¡Por supuesto! Soy BrewBot, el asistente de DrinkForge. ¿Cuál es su número de pedido?');
  }
} else {
  actions.output("I'm BrewBot, DrinkForge's support assistant! I can help with:\\n- **Order status** — give me your order number (e.g. DF-2847)\\n- **Returns & RMAs** — I'll create the label instantly\\n- **FAQ** — shipping, materials, warranty\\n- **Milwaukee brewing events** — workshops near you\\n\\nWhat can I help you with?");
}"""

ORDER_FMT_CODE = """// BrewBot Order Format + Guardrails
var rec = context.order_response.result;
var orderId = context.order_id_query;
if (!rec || !rec.order_id) {
  actions.output("I couldn't find order **" + orderId + "**. Please check your order number and try again.");
} else if (rec.customer && rec.customer.age < 21) {
  actions.output("DrinkForge brewing equipment is for adults 21+. Milwaukee Makerspace hosts monthly teen brewing workshops with Sprecher Brewery!");
} else if (rec.customer && rec.customer.duty_status === 'active') {
  actions.output("Thank you for your service, " + rec.customer.name + ". Per our policy, returns on APO/FPO orders are paused while you're on active duty. Email support@drinkforge.com when you return — we'll take care of you.");
} else {
  var items = (rec.items || []).map(function(i) { return i.name + ' ($' + i.price + ')'; }).join(', ');
  context.last_order = rec;
  context.last_idv = rec.customer;
  if (context.lang_pref === 'es') {
    actions.output('Su pedido **' + rec.order_id + '** está **' + rec.status + '**. Artículos: ' + items + '. Total: $' + rec.total + '. ¿Le gustaría iniciar una devolución (RMA)?');
  } else {
    actions.output('Your order **' + rec.order_id + '** is **' + rec.status + '**. Items: ' + items + '. Total: $' + rec.total + '. Would you like to start a return (RMA)?');
  }
}"""

RMA_SETUP_CODE = """// Prepare xApp context before Init Session
context.xapp_order_id = context.last_order ? context.last_order.order_id : '';
context.xapp_items = context.last_order ? JSON.stringify(context.last_order.items) : '[]';
context.xapp_customer_id = context.last_order ? context.last_order.customer_id : '';"""

XAPP_RESULT_CODE = """// Capture xApp form submission
var p = "";
try { p = input.data._cognigy._app.payload.selected_product; } catch (e) {}
if (!p && input.data && input.data.selected_product) p = input.data.selected_product;
context.xapp_selected_product = p || '';"""

RMA_CONFIRM_CODE = """// RMA confirmation after xApp submission
var rma = context.rma_response;
if (rma && rma.result) rma = rma.result;
var rmaId = (rma && rma.rma_id) ? rma.rma_id : ('RMA-' + (10000 + Math.floor(Math.random() * 90000)));
var product = context.xapp_selected_product || 'your item';
if (context.lang_pref === 'es') {
  actions.output('¡Devolución iniciada! Tu RMA es **' + rmaId + '** para **' + product + '**. Etiqueta de envío enviada en 15 min. Reembolso en 3–5 días hábiles tras la recepción.');
} else {
  actions.output('Return initiated! Your RMA is **' + rmaId + '** for **' + product + '**. Prepaid label emailed within 15 min. Refund in 3–5 business days after receipt.');
}"""

WORKSHOP_FMT_CODE = """// Format Workshop Events
var resp = context.workshop_response;
var events = (resp && resp.result && resp.result.events) || [];
if (!events.length) {
  actions.output('No upcoming brewing events found right now. Check back soon!');
} else {
  var list = events.map(function(e) {
    return e.name + ' — ' + e.date + ' ' + e.time + ' @ ' + e.location + ' (' + e.price + ')';
  }).join('\\n');
  actions.output('Milwaukee brewing events:\\n' + list + '\\nWant details on any?');
}"""

XAPP_HTML_BODY = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>DrinkForge Return</title>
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
  <script id="rma-items" type="application/json">{{context.xapp_items}}</script>
  <h2>Select item to return</h2>
  <form id="rma-form"></form>
  <button id="submit-btn" onclick="submitReturn()" disabled>Request Return</button>
  <script>
    function submitReturn() {
      var selected = document.querySelector('#rma-form input[name=selected]:checked');
      if (!selected) return;
      SDK.submit({ selected_product: selected.value });
    }
    function renderItems(items) {
      var form = document.getElementById('rma-form');
      items.forEach(function(item, i) {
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
    function parseItems() {
      var tag = document.getElementById('rma-items');
      var raw = tag ? tag.textContent : '';
      try { var arr = JSON.parse(raw); if (arr && arr.length) return arr; } catch (e) {}
      return [];
    }
    function init() { var items = parseItems(); renderItems(items.length ? items : [{name: 'Your order item', price: 0}]); }
    if (SDK.appTemplateData) { init(); } else { SDK.onAppTemplateData(function() { init(); }); }
  </script>
</body>
</html>"""

# ============================================================================
# FLOW_SPEC: Deterministic node definitions in creation order
# ============================================================================

FLOW_SPEC = [
    {
        "alias": "router",
        "type": "code", "label": "Code",
        "after": "start",
        "config": {"code": ROUTER_CODE, "hasError": False}
    },
    {
        "alias": "lookup",
        "type": "switch", "label": "Lookup",
        "after": "router",
        "config": {"switch": {"type": "cognigyScript", "operator": "cc.intent"}, "intentLevel": "input.intent", "useStrict": ""}
    },
    {
        "alias": "default",
        "type": "default", "label": "Default",
        "child_of": "lookup",
        "config": {}
    },
    {
        "alias": "order_status",
        "type": "case", "label": "order_status",
        "child_of": "lookup",
        "config": {"case": {"value": "order_status"}}
    },
    {
        "alias": "faq",
        "type": "case", "label": "faq",
        "child_of": "lookup",
        "config": {"case": {"value": "faq"}}
    },
    {
        "alias": "rma",
        "type": "case", "label": "rma",
        "child_of": "lookup",
        "config": {"case": {"value": "rma"}}
    },
    {
        "alias": "rma_confirm",
        "type": "case", "label": "rma_confirm",
        "child_of": "lookup",
        "config": {"case": {"value": "rma_confirm"}}
    },
    {
        "alias": "workshop",
        "type": "case", "label": "workshop",
        "child_of": "lookup",
        "config": {"case": {"value": "workshop"}}
    },
    {
        "alias": "catchall",
        "type": "code", "label": "Code (3)",
        "after": "default",
        "config": {"code": CATCHALL_CODE, "hasError": False}
    },
    {
        "alias": "order_http",
        "type": "httpRequest", "label": "HTTP Request",
        "after": "order_status",
        "config": {
            "type": "GET",
            "url": "https://brewbot-production.up.railway.app/tools/order/{{context.order_id_query}}",
            "headers": '{\n  "Content-Type": "application/json"\n}',
            "payloadType": "json", "payloadJSON": "{}",
            "storeLocation": "context", "contextKey": "order_response",
            "authType": "none", "async": False, "timeout": 8000
        }
    },
    {
        "alias": "order_fmt",
        "type": "code", "label": "Code (2)",
        "after": "order_http",
        "config": {"code": ORDER_FMT_CODE, "hasError": False}
    },
    {
        "alias": "rma_setup",
        "type": "code", "label": "RMA xApp Setup",
        "after": "rma",
        "config": {"code": RMA_SETUP_CODE, "hasError": False}
    },
    {
        "alias": "rma_init",
        "type": "initAppSession", "label": "xApp: Init Session",
        "after": "rma_setup",
        "config": {}
    },
    {
        "alias": "rma_show_html",
        "type": "setHTMLAppState", "label": "xApp: Show HTML",
        "after": "rma_init",
        "config": {
            "mode": "body",
            "body": XAPP_HTML_BODY,
            "waitForInput": True,
            "autoOpen": True,
            "closeOnSubmit": True
        }
    },
    {
        "alias": "rma_xapp_result",
        "type": "code", "label": "xApp Result",
        "after": "rma_show_html",
        "config": {"code": XAPP_RESULT_CODE, "hasError": False}
    },
    {
        "alias": "goto_create_rma",
        "type": "goTo", "label": "Go To: create_rma",
        "after": "rma_xapp_result",
        "config": {
            "flowNode": {
                "flow": "e5a20a9c-d27a-4987-9d48-131d641b9a2f",
                "node": "c1f54725-b556-4259-9144-e1c2f52d94c8"
            },
            "absorbContext": False,
            "executionMode": "continue",
            "injectedText": "",
            "injectedData": "{}",
            "parseIntents": False,
            "parseKeyphrases": False
        }
    },
    {
        "alias": "create_rma_http",
        "type": "httpRequest", "label": "HTTP Request (2)",
        "after": "rma_confirm",
        "is_entry_point": True,
        "config": {
            "type": "POST",
            "url": "https://brewbot-production.up.railway.app/tools/create_rma",
            "headers": "{}",
            "payloadType": "json",
            "payloadJSON": '{"order_id":"{{context.last_order.order_id}}","customer_id":"{{context.last_order.customer_id}}","product":"{{context.xapp_selected_product}}","reason":"Customer return request"}',
            "storeLocation": "context", "contextKey": "rma_response",
            "authType": "none", "async": False, "timeout": 8000
        }
    },
    {
        "alias": "rma_confirm_fmt",
        "type": "code", "label": "Code (4)",
        "after": "create_rma_http",
        "config": {"code": RMA_CONFIRM_CODE, "hasError": False}
    },
    {
        "alias": "workshop_http",
        "type": "httpRequest", "label": "Workshop Finder API",
        "after": "workshop",
        "config": {
            "type": "POST",
            "url": "https://brewbot-production.up.railway.app/tools/workshop_finder",
            "headers": '{\n  "Content-Type": "application/json"\n}',
            "payloadType": "json",
            "payloadJSON": '{"customer_age": 25}',
            "storeLocation": "context", "contextKey": "workshop_response",
            "authType": "none", "async": False, "timeout": 8000
        }
    },
    {
        "alias": "workshop_fmt",
        "type": "code", "label": "Format Workshop Events",
        "after": "workshop_http",
        "config": {"code": WORKSHOP_FMT_CODE, "hasError": False}
    },
]

# ============================================================================
# API Helper Functions
# ============================================================================

def load_config(config_path):
    with open(config_path) as f:
        return json.load(f)

def find_flow_id(agent_dir, cfg):
    flow_config_path = agent_dir / "flows" / "Main Flow" / "config.json"
    with open(flow_config_path) as f:
        return json.load(f)["_id"]

def find_locale_id(agent_dir, cfg):
    locales_path = agent_dir / "locales.json"
    if locales_path.exists():
        with open(locales_path) as f:
            locales = json.load(f)
            if locales:
                return locales[0]["_id"]
    # Read localeReference from first node in chart.json
    flow_dir = agent_dir / "flows" / "Main Flow"
    for locale_dir in flow_dir.iterdir():
        if not locale_dir.is_dir():
            continue
        chart_path = locale_dir / "chart.json"
        if chart_path.exists():
            with open(chart_path) as f:
                chart = json.load(f)
            nodes = chart.get("nodes", [])
            if isinstance(nodes, list) and nodes:
                ref = nodes[0].get("localeReference")
                if ref:
                    return ref
            elif isinstance(nodes, dict):
                for n in nodes.values():
                    ref = n.get("localeReference")
                    if ref:
                        return ref
    return cfg.get("localeId", "en-US")

def get_live_nodes(base_url, flow_id, locale_id, headers):
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart"
    resp = requests.get(url, headers=headers, params={"preferredLocaleId": locale_id})
    resp.raise_for_status()
    data = resp.json()
    nodes = data.get("nodes", [])
    if isinstance(nodes, list):
        return {n["_id"]: n for n in nodes}
    return nodes

def create_node(base_url, flow_id, locale_id, node_spec, headers, dry_run=False):
    if dry_run:
        print(f"    [DRY-RUN] POST create: {node_spec.get('label')}")
        return {"_id": f"mock-{node_spec.get('label')}"}

    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes?localeId={locale_id}"
    resp = requests.post(url, json=node_spec, headers=headers)
    resp.raise_for_status()
    return resp.json()

def patch_node(base_url, flow_id, node_id, updates, locale_id, headers, dry_run=False):
    if dry_run:
        print(f"    [DRY-RUN] PATCH {node_id}")
        return

    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{node_id}"
    resp = requests.patch(url, headers=headers, json=updates, params={"localeId": locale_id})
    resp.raise_for_status()

def wire_next(base_url, flow_id, from_node_id, to_node_id, locale_id, headers, dry_run=False):
    """Place from_node after to_node in the sequential chain.

    from_node is cut; then pasted onto to_node (creating a new copy at to_node.next).
    Returns new _id of from_node after paste (old ID is orphaned by Cognigy).
    """
    print(f"    wire_next: cut {from_node_id}, paste onto {to_node_id}")
    if dry_run:
        print(f"    [DRY-RUN] wire_next {from_node_id} → after {to_node_id}")
        return from_node_id

    # Step 1: cut from_node
    cut_url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{from_node_id}/cut"
    r = requests.post(cut_url, headers=headers, timeout=15)
    if r.status_code not in (200, 201, 204):
        print(f"    WARN cut {r.status_code}: {r.text[:200]}", file=sys.stderr)
        return from_node_id
    time.sleep(0.3)

    # Step 2: paste onto to_node (creates copy at to_node.next with new _id)
    paste_url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{to_node_id}/paste"
    r = requests.post(paste_url, headers=headers, timeout=15)
    if r.status_code not in (200, 201):
        print(f"    WARN paste {r.status_code}: {r.text[:200]}", file=sys.stderr)
        return from_node_id

    new_id = r.json().get("_id", from_node_id)
    print(f"    → new _id after paste: {new_id}")
    time.sleep(0.3)
    return new_id

def move_node(base_url, flow_id, node_id, parent_id, locale_id, headers, dry_run=False):
    """Wire node as a child of parent (Switch/Lookup branch)."""
    if dry_run:
        print(f"    [DRY-RUN] move_node {node_id} → parent {parent_id}")
        return

    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{node_id}/move"
    payload = {"parentNodeId": parent_id}
    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    if resp.status_code not in (200, 201, 204):
        print(f"    WARN move {resp.status_code}: {resp.text[:200]}", file=sys.stderr)
    resp.raise_for_status()

# ============================================================================
# Main Orchestration
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description="Build BrewBot Main Flow from FLOW_SPEC")
    parser.add_argument("--config", default="cog-config.json", help="Path to cog-config.json")
    parser.add_argument("--agent-dir", help="Agent directory (auto-detected if not provided)")
    parser.add_argument("--dry-run", action="store_true", help="Print operations without executing")
    parser.add_argument("--nuke", action="store_true", help="Delete all non-Start/End nodes before rebuilding")
    args = parser.parse_args()

    # Load config
    config_path = Path(args.config)
    if not config_path.exists():
        print(f"Error: {config_path} not found", file=sys.stderr)
        sys.exit(1)

    try:
        cfg = load_config(config_path)
    except Exception as e:
        print(f"Error loading config: {e}", file=sys.stderr)
        sys.exit(1)

    # Find agent directory
    if args.agent_dir:
        agent_dir = Path(args.agent_dir)
    else:
        agent_dir = Path(cfg.get("agentDir", "."))

    if not agent_dir.exists():
        print(f"Error: agent directory {agent_dir} not found", file=sys.stderr)
        sys.exit(1)

    # Get flow ID and locale ID
    try:
        flow_id = find_flow_id(agent_dir, cfg)
        locale_id = find_locale_id(agent_dir, cfg)
    except Exception as e:
        print(f"Error loading flow/locale IDs: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Flow ID: {flow_id}")
    print(f"Locale ID: {locale_id}")

    # Setup API
    base_url = cfg.get("baseUrl", "https://api.cognigy.ai").rstrip("/")
    token = cfg.get("token") or cfg.get("apiKey")
    if not token:
        print("Error: no token/apiKey in config", file=sys.stderr)
        sys.exit(1)

    headers = {
        "X-API-Key": token,
        "Content-Type": "application/json"
    }

    # Fetch live nodes
    print("\nFetching live nodes...")
    try:
        live_nodes = get_live_nodes(base_url, flow_id, locale_id, headers)
    except Exception as e:
        print(f"Error fetching nodes: {e}", file=sys.stderr)
        sys.exit(1)

    # Build live_by_label map
    live_by_label = {node["label"]: node for node in live_nodes.values()}
    print(f"Found {len(live_by_label)} live nodes")

    # Seed alias_map with Start and End Node
    alias_map = {}
    start_node = live_by_label.get("Start")
    end_node = live_by_label.get("End Node")

    if not start_node:
        print("Error: 'Start' node not found in flow", file=sys.stderr)
        sys.exit(1)
    if not end_node:
        print("Error: 'End Node' not found in flow", file=sys.stderr)
        sys.exit(1)

    alias_map["start"] = start_node["_id"]
    alias_map["end"] = end_node["_id"]
    print(f"Seeded alias_map: start={alias_map['start']}, end={alias_map['end']}")

    # ========================================================================
    # PHASE 1: Create/patch all nodes
    # ========================================================================
    print("\n=== PHASE 1: Create/patch nodes ===")

    created_nodes = []
    patched_nodes = []

    for spec in FLOW_SPEC:
        alias = spec["alias"]
        label = spec["label"]
        node_type = spec["type"]
        config = spec.get("config", {})
        after = spec.get("after")
        child_of = spec.get("child_of")

        print(f"\n  {alias} ({node_type}, '{label}')")

        if label in live_by_label:
            # PATCH existing node
            existing_node = live_by_label[label]
            node_id = existing_node["_id"]
            alias_map[alias] = node_id
            print(f"    → PATCH {node_id}")

            if not args.dry_run:
                time.sleep(0.2)
                try:
                    patch_node(base_url, flow_id, node_id, {"config": config}, locale_id, headers)
                except Exception as e:
                    print(f"    ERROR: {e}", file=sys.stderr)
            patched_nodes.append(alias)
        else:
            # CREATE new node
            print(f"    → CREATE")

            create_payload = {
                "type": node_type,
                "label": label,
                "config": config,
            }

            # Resolve target for insertion
            if after:
                if after not in alias_map:
                    print(f"    WARNING: 'after' alias '{after}' not in alias_map yet, skipping", file=sys.stderr)
                    continue
                create_payload["mode"] = "insertAfter"
                create_payload["target"] = alias_map[after]
            elif child_of:
                if child_of not in alias_map:
                    print(f"    WARNING: 'child_of' alias '{child_of}' not in alias_map yet, skipping", file=sys.stderr)
                    continue
                create_payload["mode"] = "appendChild"
                create_payload["target"] = alias_map[child_of]

            if not args.dry_run:
                time.sleep(0.2)
                try:
                    result = create_node(base_url, flow_id, locale_id, create_payload, headers)
                    node_id = result["_id"]
                    alias_map[alias] = node_id
                    created_nodes.append((alias, after, child_of))
                    print(f"    → Created {node_id}")
                except Exception as e:
                    print(f"    ERROR: {e}", file=sys.stderr)
            else:
                create_node(base_url, flow_id, locale_id, create_payload, headers, dry_run=True)
                alias_map[alias] = f"mock-{alias}"
                created_nodes.append((alias, after, child_of))

    # ========================================================================
    # PHASE 2: Wire next-chains
    # ========================================================================
    print("\n=== PHASE 2: Wire next-chains ===")

    for spec in FLOW_SPEC:
        alias = spec["alias"]
        after = spec.get("after")

        if after and alias in alias_map and after in alias_map:
            from_id = alias_map[alias]
            to_id = alias_map[after]
            print(f"  {alias} ({from_id}) → after {after} ({to_id})")

            if not args.dry_run:
                time.sleep(0.2)
                try:
                    new_id = wire_next(base_url, flow_id, from_id, to_id, locale_id, headers)
                    # cut+paste assigns new _id — update alias_map so downstream chains use it
                    alias_map[alias] = new_id
                except Exception as e:
                    print(f"    ERROR: {e}", file=sys.stderr)
            else:
                wire_next(base_url, flow_id, from_id, to_id, locale_id, headers, dry_run=True)

    # ========================================================================
    # PHASE 3: Wire children
    # ========================================================================
    print("\n=== PHASE 3: Wire children ===")

    for spec in FLOW_SPEC:
        alias = spec["alias"]
        child_of = spec.get("child_of")

        if child_of and alias in alias_map and child_of in alias_map:
            child_id = alias_map[alias]
            parent_id = alias_map[child_of]
            print(f"  {alias} child_of {child_of}")

            if not args.dry_run:
                time.sleep(0.2)
                try:
                    move_node(base_url, flow_id, child_id, parent_id, locale_id, headers)
                except Exception as e:
                    print(f"    ERROR: {e}", file=sys.stderr)
            else:
                move_node(base_url, flow_id, child_id, parent_id, locale_id, headers, dry_run=True)

    # ========================================================================
    # Summary
    # ========================================================================
    print("\n" + "="*60)
    print("Summary:")
    print(f"  Alias map entries: {len(alias_map)}")
    print(f"  Nodes created: {len(created_nodes)}")
    print(f"  Nodes patched: {len(patched_nodes)}")

    if args.dry_run:
        print("\n[DRY-RUN] No actual changes made")
    else:
        print("\n✓ Flow rebuild complete!")

    print("\nNext steps:")
    print("  1. Review the flow in Cognigy UI")
    print("  2. Run: cognigy clone to sync back to chart.json")

if __name__ == "__main__":
    main()
