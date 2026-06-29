#!/usr/bin/env python3
"""cognigy_bootstrap.py — Bootstrap or repair a Cognigy flow from chart.json.

`cognigy restore` only PATCHES existing nodes — it silently skips nodes whose
_id doesn't exist in the live flow (e.g., after a fresh project or when nodes
are added to chart.json manually).  This script fills that gap:

  - For each node in chart.json: PATCH if it exists, POST (create) if it doesn't.
  - Tracks created ID mapping so chart.json can be updated to reflect real IDs.
  - Handles wiring (parent/next) via moveChartNode after all nodes exist.

Usage:
    python scripts/cognigy_bootstrap.py --config /path/to/cog-config.json [--dry-run]

After running, do:
    cognigy clone -c /path/to/cog-config.json -y   # sync chart.json with real IDs
"""
import argparse
import json
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("requests not installed: pip install requests")


def load_config(config_path: str) -> dict:
    p = Path(config_path)
    if not p.exists():
        sys.exit(f"Config not found: {config_path}")
    return json.loads(p.read_text())


def cognigy_headers(api_key: str) -> dict:
    return {"X-API-Key": api_key, "Content-Type": "application/json"}


def get_live_nodes(base_url: str, api_key: str, flow_id: str, locale_id: str) -> dict:
    """Return {_id: node} for all nodes currently in the live flow."""
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart"
    params = {"preferredLocaleId": locale_id}
    r = requests.get(url, headers=cognigy_headers(api_key), params=params, timeout=15)
    r.raise_for_status()
    data = r.json()
    return {n["_id"]: n for n in data.get("nodes", [])}


def create_node(base_url: str, api_key: str, flow_id: str, node: dict,
                target_id: str | None, is_child: bool, dry_run: bool) -> str:
    """POST a new node, return the real _id assigned by the server.

    Valid modes (TCreateChartNodeType):
      "append" | "prepend" | "appendChild" | "prependChild" |
      "insertChildAt" | "insertAfter" | "insertBefore"
    """
    SERVER_FIELDS = ("_id", "referenceId", "localeReference", "createdAt", "lastChanged",
                     "createdBy", "lastChangedBy")
    payload = {k: v for k, v in node.items() if k not in SERVER_FIELDS}
    # "appendChild" = add as last child of target (for case nodes under switch)
    # "insertAfter" = add after target as next sequential node
    if target_id:
        payload["mode"] = "appendChild" if is_child else "insertAfter"
        payload["target"] = target_id
    else:
        payload["mode"] = "append"
    print(f"  CREATE {node['type']} '{node.get('label', '?')}' mode={payload['mode']} target={target_id}")
    if dry_run:
        return f"DRY_RUN_{node['_id']}"
    locale_id_val = node.get("localeReference", "")
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes"
    params = {"localeId": locale_id_val} if locale_id_val else {}
    r = requests.post(url, headers=cognigy_headers(api_key), json=payload, params=params, timeout=15)
    if r.status_code not in (200, 201):
        print(f"    ERROR {r.status_code}: {r.text[:400]}", file=sys.stderr)
        return node["_id"]  # keep old id, caller handles
    return r.json()["_id"]


def patch_node(base_url: str, api_key: str, flow_id: str, node_id: str, node: dict, dry_run: bool):
    """PATCH an existing node's config/label."""
    payload = {k: v for k, v in node.items()
               if k in ("config", "label", "comment", "isDisabled", "isEntryPoint", "analyticsLabel")}
    print(f"  PATCH  {node['type']} '{node.get('label', '?')}' ({node_id})")
    if dry_run:
        return
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{node_id}"
    r = requests.patch(url, headers=cognigy_headers(api_key), json=payload, timeout=15)
    if r.status_code not in (200, 201, 204):
        print(f"    WARN {r.status_code}: {r.text[:200]}", file=sys.stderr)


def move_node(base_url: str, api_key: str, flow_id: str, node_id: str,
              parent_id: str | None, prev_sibling_id: str | None, dry_run: bool):
    """Wire a node under a parent via moveChartNode (children[] only — NOT next chains)."""
    print(f"  MOVE   {node_id} → parent={parent_id} prev={prev_sibling_id}")
    if dry_run:
        return
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{node_id}/move"
    payload: dict = {}
    if parent_id:
        payload["parentNodeId"] = parent_id
    if prev_sibling_id:
        payload["previousSiblingNodeId"] = prev_sibling_id
    r = requests.post(url, headers=cognigy_headers(api_key), json=payload, timeout=15)
    if r.status_code not in (200, 201, 204):
        print(f"    WARN {r.status_code}: {r.text[:200]}", file=sys.stderr)


def wire_next(base_url: str, api_key: str, flow_id: str,
              source_id: str, target_id: str, dry_run: bool) -> str:
    """Establish a `next` (sequential) relationship via cut+paste.

    moveChartNode only wires children[] (Switch branches). The ONLY API that
    sets a `next` pointer is cut+paste: cut the target, paste it onto the source.
    Cognigy creates a COPY of the cut node with a new server-assigned _id at
    source.next; the original cut node is orphaned (effectively deleted).

    Returns the new real _id of the pasted copy, or target_id on dry-run/error.
    """
    print(f"  WIRE_NEXT {source_id} → {target_id} (cut+paste)")
    if dry_run:
        return target_id

    # Step 1: cut the target node
    cut_url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{target_id}/cut"
    r = requests.post(cut_url, headers=cognigy_headers(api_key), timeout=15)
    if r.status_code not in (200, 201, 204):
        print(f"    WARN cut {r.status_code}: {r.text[:200]}", file=sys.stderr)
        return target_id
    time.sleep(0.3)

    # Step 2: paste onto the source node (creates a copy at source.next)
    paste_url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{source_id}/paste"
    r = requests.post(paste_url, headers=cognigy_headers(api_key), timeout=15)
    if r.status_code not in (200, 201):
        print(f"    WARN paste {r.status_code}: {r.text[:200]}", file=sys.stderr)
        return target_id

    new_id = r.json().get("_id", target_id)
    print(f"    → new _id after paste: {new_id}")
    time.sleep(0.3)
    return new_id


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, help="Path to cog-config.json")
    ap.add_argument("--dry-run", action="store_true", help="Print what would happen, don't call the API")
    args = ap.parse_args()

    cfg = load_config(args.config)
    base_url = cfg["baseUrl"].rstrip("/")
    api_key = cfg["apiKey"]
    agent_dir = Path(cfg.get("agentDir", "./cognigy/agent"))
    locale_id = cfg.get("localeId", "")

    # Find the flow
    flow_config_path = agent_dir / "flows" / "Main Flow" / "config.json"
    if not flow_config_path.exists():
        sys.exit(f"Flow config not found: {flow_config_path}")
    flow_id = json.loads(flow_config_path.read_text())["_id"]
    print(f"Flow ID: {flow_id}")

    # Find the locale (from locales.json if not in config)
    if not locale_id:
        locales_path = agent_dir / "flows" / "locales.json"
        if locales_path.exists():
            locales = json.loads(locales_path.read_text())
            locale_id = locales[0]["_id"] if locales else ""
    if not locale_id:
        sys.exit("Could not determine locale ID. Add 'localeId' to config.")
    print(f"Locale ID: {locale_id}")

    # Load chart
    chart_path = agent_dir / "flows" / "Main Flow" / "en-US" / "chart.json"
    chart = json.loads(chart_path.read_text())
    local_nodes = {n["_id"]: n for n in chart["nodes"]}
    local_relations = {r["node"]: r for r in chart["relations"]}

    # Fetch live nodes
    print("\nFetching live flow state...")
    if args.dry_run:
        live_nodes: dict = {}
    else:
        live_nodes = get_live_nodes(base_url, api_key, flow_id, locale_id)
    print(f"  Live nodes: {len(live_nodes)}, local nodes: {len(local_nodes)}")

    # Build a parent-lookup from relations for target discovery
    node_parent: dict[str, str | None] = {}  # node_id → parent_id (from children or next)
    for rid, r in local_relations.items():
        for child in r.get("children", []):
            node_parent[child] = rid
        nxt = r.get("next")
        if nxt:
            node_parent[nxt] = rid

    # Pass 1: Create missing + patch existing
    id_map: dict[str, str] = {}  # old_id → real_id (for newly created nodes)
    print("\n--- Pass 1: Create / Patch nodes ---")
    for old_id, node in local_nodes.items():
        if node.get("localeReference") != locale_id:
            continue  # skip nodes from other locales
        if old_id in live_nodes:
            patch_node(base_url, api_key, flow_id, old_id, node, args.dry_run)
            id_map[old_id] = old_id
        else:
            parent_old = node_parent.get(old_id)
            target_id = id_map.get(parent_old, parent_old) if parent_old else None
            # is_child = True when old_id appears in parent's "children" list
            is_ch = any(old_id in r.get("children", []) for r in local_relations.values())
            real_id = create_node(base_url, api_key, flow_id, node, target_id, is_ch, args.dry_run)
            id_map[old_id] = real_id
            if old_id != real_id:
                print(f"    → real ID: {real_id}")
        time.sleep(0.1)

    # Pass 2: Wire newly created nodes
    # children[] relations → moveChartNode
    # next (sequential) relations → cut+paste (the only API that sets next pointers)
    new_node_ids = {old: real for old, real in id_map.items() if old != real}
    if new_node_ids:
        print(f"\n--- Pass 2: Wire {len(new_node_ids)} newly created nodes ---")
        for old_id, real_id in new_node_ids.items():
            # Find parent — check both children (branch) and next (sequential) relationships
            parent_old_id = None
            is_child = False
            for rid, r in local_relations.items():
                if old_id in r.get("children", []):
                    parent_old_id = rid
                    is_child = True
                    break
                if r.get("next") == old_id:
                    parent_old_id = rid
                    is_child = False
                    break
            if not parent_old_id:
                continue  # no parent found (top-level node, already placed)
            parent_real_id = id_map.get(parent_old_id, parent_old_id)
            if is_child:
                # Branch wiring: moveChartNode works for children[]
                siblings = local_relations[parent_old_id].get("children", [])
                idx = siblings.index(old_id)
                prev_old = siblings[idx - 1] if idx > 0 else None
                prev_real = id_map.get(prev_old, prev_old) if prev_old else None
                move_node(base_url, api_key, flow_id, real_id,
                          parent_real_id, prev_real, args.dry_run)
            else:
                # Sequential wiring: MUST use cut+paste — moveChartNode cannot set next pointers.
                # wire_next returns the new server-assigned _id of the pasted copy; update id_map
                # so any downstream nodes referencing real_id can find the updated id.
                new_real_id = wire_next(base_url, api_key, flow_id,
                                        parent_real_id, real_id, args.dry_run)
                if new_real_id != real_id:
                    id_map[old_id] = new_real_id
                    print(f"    id_map updated: {old_id} → {new_real_id}")
            time.sleep(0.1)
    else:
        print("\nAll nodes already exist — no wiring needed.")

    print("\n✓ Bootstrap complete.")
    if new_node_ids:
        print("\nIMPORTANT: New nodes were created with server-assigned IDs.")
        print("Run `cognigy clone` to sync chart.json with the real IDs:")
        print("  cognigy clone -c /path/to/cog-config.json -y")
        print("\nID mapping (old → real):")
        for old, real in new_node_ids.items():
            print(f"  {old} → {real}")


if __name__ == "__main__":
    main()
