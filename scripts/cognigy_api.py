#!/usr/bin/env python3
"""Shared Cognigy REST API primitives. Import from here; do not duplicate."""

import json
import sys
import time
from pathlib import Path
import requests

SERVER_FIELDS = (
    "_id", "referenceId", "localeReference", "createdAt", "lastChanged",
    "createdBy", "lastChangedBy",
)

COGNIGY_API_TIMEOUT = 15  # seconds, used at every request site

def make_headers(api_key: str) -> dict:
    return {"X-API-Key": api_key, "Content-Type": "application/json"}

def load_config(config_path) -> dict:
    """Load JSON config. Exits with message if file not found."""
    p = Path(config_path)
    if not p.exists():
        print(f"Error: config file {p} not found", file=sys.stderr)
        sys.exit(1)
    return json.loads(p.read_text())

def find_flow_id(agent_dir: Path) -> str:
    flow_config = agent_dir / "flows" / "Main Flow" / "config.json"
    return json.loads(flow_config.read_text())["_id"]

def find_locale_id(agent_dir: Path, fallback: str = "en-US") -> str:
    """Reads localeReference from chart.json nodes; falls back to fallback arg."""
    locales_path = agent_dir / "locales.json"
    if locales_path.exists():
        locales = json.loads(locales_path.read_text())
        if locales:
            return locales[0]["_id"]
    # Scan locale subdirs of Main Flow for localeReference in chart.json
    flow_dir = agent_dir / "flows" / "Main Flow"
    for locale_dir in flow_dir.iterdir():
        if not locale_dir.is_dir():
            continue
        chart_path = locale_dir / "chart.json"
        if chart_path.exists():
            chart = json.loads(chart_path.read_text())
            nodes = chart.get("nodes", [])
            if isinstance(nodes, list):
                for n in nodes:
                    ref = n.get("localeReference")
                    if ref:
                        return ref
            elif isinstance(nodes, dict):
                for n in nodes.values():
                    ref = n.get("localeReference")
                    if ref:
                        return ref
    return fallback

def get_live_nodes(base_url: str, flow_id: str, locale_id: str, headers: dict,
                   timeout: int = COGNIGY_API_TIMEOUT) -> dict:
    """Return {_id: node} for all live nodes in the flow."""
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart"
    r = requests.get(url, headers=headers, params={"preferredLocaleId": locale_id}, timeout=timeout)
    r.raise_for_status()
    nodes = r.json().get("nodes", [])
    if isinstance(nodes, list):
        return {n["_id"]: n for n in nodes}
    return nodes  # already a dict keyed by _id

def create_node(base_url: str, flow_id: str, locale_id: str, payload: dict,
                headers: dict, timeout: int = COGNIGY_API_TIMEOUT,
                dry_run: bool = False) -> dict:
    """POST a new node. payload must have mode, target, type, label, config already set.
    Strips SERVER_FIELDS before sending. Returns full response dict."""
    clean = {k: v for k, v in payload.items() if k not in SERVER_FIELDS}
    label = clean.get("label", "?")
    print(f"  CREATE {clean.get('type', '?')} '{label}'")
    if dry_run:
        return {"_id": f"dry-run-{label}"}
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes"
    r = requests.post(url, headers=headers, json=clean,
                      params={"localeId": locale_id}, timeout=timeout)
    r.raise_for_status()
    return r.json()

def patch_node(base_url: str, flow_id: str, node_id: str, updates: dict,
               headers: dict, locale_id: str | None = None,
               timeout: int = COGNIGY_API_TIMEOUT, dry_run: bool = False) -> None:
    """PATCH a node's config in place. No structural change."""
    print(f"  PATCH  {node_id}")
    if dry_run:
        return
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{node_id}"
    params = {"localeId": locale_id} if locale_id else {}
    r = requests.patch(url, headers=headers, json=updates, params=params, timeout=timeout)
    r.raise_for_status()

def move_node(base_url: str, flow_id: str, node_id: str, parent_id: str,
              headers: dict, prev_sibling_id: str | None = None,
              timeout: int = COGNIGY_API_TIMEOUT, dry_run: bool = False) -> None:
    """Wire node as a child of parent (Switch/Lookup branches)."""
    print(f"  MOVE   {node_id} → parent={parent_id}")
    if dry_run:
        return
    payload = {"parentNodeId": parent_id}
    if prev_sibling_id:
        payload["previousSiblingNodeId"] = prev_sibling_id
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{node_id}/move"
    r = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if r.status_code not in (200, 201, 204):
        print(f"    WARN move {r.status_code}: {r.text[:200]}", file=sys.stderr)
    r.raise_for_status()

def wire_next(base_url: str, flow_id: str, from_node_id: str, to_node_id: str,
              headers: dict, timeout: int = COGNIGY_API_TIMEOUT,
              dry_run: bool = False) -> str:
    """Place from_node AFTER to_node in the sequential chain via cut+paste.

    Cognigy's only API for setting a `next` pointer: cut from_node, paste onto
    to_node. The server creates a copy of from_node at to_node.next with a new
    server-assigned _id; the original is orphaned.

    Returns the new _id of from_node. Caller must update any alias_map entry.
    Returns from_node_id unchanged on dry-run or API error.
    """
    print(f"  WIRE   {from_node_id} → after {to_node_id}")
    if dry_run:
        return from_node_id
    # Step 1: cut from_node
    cut_url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{from_node_id}/cut"
    r = requests.post(cut_url, headers=headers, timeout=timeout)
    if r.status_code not in (200, 201, 204):
        print(f"    WARN cut {r.status_code}: {r.text[:200]}", file=sys.stderr)
        return from_node_id
    time.sleep(0.3)
    # Step 2: paste onto to_node → from_node appears after to_node
    paste_url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{to_node_id}/paste"
    r = requests.post(paste_url, headers=headers, timeout=timeout)
    if r.status_code not in (200, 201):
        print(f"    WARN paste {r.status_code}: {r.text[:200]}", file=sys.stderr)
        return from_node_id
    new_id = r.json().get("_id", from_node_id)
    print(f"    → new _id: {new_id}")
    time.sleep(0.3)
    return new_id
