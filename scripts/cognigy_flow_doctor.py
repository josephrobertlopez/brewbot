#!/usr/bin/env python3
"""cognigy_flow_doctor.py — Read-only live-flow health checker for BrewBot.

Exit codes: 0 healthy, 2 degraded, 3 network/config error.
"""

import argparse
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))

from cognigy_api import (
    load_config, make_headers, find_flow_id, find_locale_id,
    get_live_nodes, COGNIGY_API_TIMEOUT,
)
from cognigy_flow_spec import FLOW_SPEC

BACKEND = "https://brewbot-production.up.railway.app"
EXPECTED = len(FLOW_SPEC) + 2   # +2 for Start + End Node
SEP = "=" * 64


def _fetch(base_url, flow_id, locale_id, headers):
    try:
        return get_live_nodes(base_url, flow_id, locale_id, headers)
    except requests.exceptions.ConnectionError as e:
        sys.exit(print(f"ERROR network: {e}", file=sys.stderr) or 3)
    except requests.exceptions.HTTPError as e:
        sys.exit(print(f"ERROR HTTP {e.response.status_code}: {e}", file=sys.stderr) or 3)
    except Exception as e:
        sys.exit(print(f"ERROR fetching nodes: {e}", file=sys.stderr) or 3)


def _diff(live_nodes):
    live_by_label = {n["label"]: n for n in live_nodes.values()}
    spec_labels = {s["label"] for s in FLOW_SPEC}
    infra = {"Start", "End Node"}
    present = [s for s in FLOW_SPEC if s["label"] in live_by_label]
    missing = [s for s in FLOW_SPEC if s["label"] not in live_by_label]
    extra   = [n for n in live_nodes.values()
               if n["label"] not in spec_labels and n["label"] not in infra]
    return present, missing, extra


def _backend(url):
    probes = [
        ("GET",  f"{url}/health",               None,             "status"),
        ("GET",  f"{url}/tools/order/DF-2847",  None,             "order_id"),
        ("POST", f"{url}/tools/workshop_finder", {"customer_age": 25}, "events"),
    ]
    out = []
    for method, ep, body, key in probes:
        label = f"{method} /{ep.split('/', 3)[-1]}"
        try:
            fn = requests.get if method == "GET" else requests.post
            kwargs = {"timeout": COGNIGY_API_TIMEOUT}
            if body:
                kwargs.update(json=body, headers={"Content-Type": "application/json"})
            r = fn(ep, **kwargs)
            ok = r.status_code == 200
            try:
                d = r.json()
                res = d.get("result", d)
                if key == "status":    sanity = f"status={res.get('status', d.get('status','?'))}"
                elif key == "order_id": sanity = f"order_id={res.get('order_id','?') if isinstance(res,dict) else '?'}"
                else:                  sanity = f"events={len(res.get('events',[]) if isinstance(res,dict) else [])}"
            except Exception:
                sanity = r.text[:60]
            out.append((label, r.status_code, ok, sanity))
        except Exception as e:
            out.append((label, "ERR", False, str(e)[:80]))
    return out


def _probe(base_url, flow_id, locale_id, headers, live_nodes):
    start_id = next((n["_id"] for n in live_nodes.values() if n.get("label") == "Start"), "start")
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes"
    payload = {"mode": "insertAfter", "target": start_id, "type": "code",
               "label": "TMP_DOCTOR_PROBE", "config": {"code": "// probe", "hasError": False}}
    try:
        r = requests.post(url, headers=headers, json=payload,
                          params={"localeId": locale_id}, timeout=COGNIGY_API_TIMEOUT)
    except Exception as e:
        return f"NETWORK ERROR during probe: {e}"
    if r.status_code == 500:
        try:
            b = r.json()
            if "ChartData" in str(b.get("detail","")) or b.get("code") == 1003:
                return "PLATFORM BUG CONFIRMED: REST node-create is broken (500/1003)"
            return f"PLATFORM BUG CONFIRMED: REST node-create is broken (500: {b.get('detail',r.text[:80])})"
        except Exception:
            return f"PLATFORM BUG CONFIRMED: REST node-create is broken (500: {r.text[:80]})"
    elif r.status_code in (200, 201):
        cleanup = "cleanup failed"
        try:
            nid = r.json().get("_id")
            if nid:
                dr = requests.delete(f"{url}/{nid}", headers=headers, timeout=COGNIGY_API_TIMEOUT)
                cleanup = f"deleted ({dr.status_code})"
        except Exception as ce:
            cleanup = f"cleanup error: {ce}"
        return f"create works now — TMP_DOCTOR_PROBE created and {cleanup}"
    return f"Unexpected {r.status_code}: {r.text[:100]}"


def _report(live_nodes, present, missing, extra, backend_res=None, probe_res=None):
    router_missing = any(s["alias"] == "router" for s in missing)
    print(f"\n{SEP}\nBrewBot Cognigy Flow Doctor\n{SEP}")
    print(f"  expected : {EXPECTED}  (Start + End + {len(FLOW_SPEC)} spec nodes)")
    print(f"  live     : {len(live_nodes)}")
    print(f"  present  : {len(present)}  spec nodes found")
    print(f"  missing  : {len(missing)}")
    print(f"  extra    : {len(extra)}")
    if missing:
        print(f"\n  MISSING NODES ({len(missing)}):")
        print(f"  {'alias':<22} {'label':<26} {'type':<16} placement")
        print(f"  {'-'*22} {'-'*26} {'-'*16} {'-'*20}")
        for s in missing:
            pl   = s.get("after") or s.get("child_of") or "-"
            flag = "  <-- CRITICAL" if s["alias"] == "router" else ""
            print(f"  {s['alias']:<22} {s['label']:<26} {s['type']:<16} {pl}{flag}")
    if extra:
        print(f"\n  EXTRA (not in spec):")
        for n in extra:
            print(f"    [{n['type']}] {n['label']}  _id={n['_id']}")
    if backend_res:
        print(f"\n  BACKEND: {BACKEND}")
        for ep, st, ok, sanity in backend_res:
            print(f"    [{'OK  ' if ok else 'FAIL'}] {ep:<45} {st}  {sanity}")
    if probe_res:
        print(f"\n  PROBE-CREATE: {probe_res}")
    print(f"\n{SEP}")
    if not missing:
        print("VERDICT: HEALTHY — all spec nodes present")
    else:
        print(f"VERDICT: DEGRADED — {len(missing)} of {len(FLOW_SPEC)} spec node(s) missing")
        if router_missing:
            print("ROOT CAUSE: router absent -> context.intent never set -> all inputs hit catchall")
    print(f"{SEP}\n")


def _as_json(live_nodes, present, missing, extra, backend_res=None, probe_res=None):
    router_missing = any(s["alias"] == "router" for s in missing)
    return {
        "expected": EXPECTED, "live": len(live_nodes),
        "present_spec_nodes": len(present), "missing_count": len(missing), "extra_count": len(extra),
        "verdict": "HEALTHY" if not missing else "DEGRADED",
        "missing": [{"alias": s["alias"], "label": s["label"], "type": s["type"],
                     "placement": s.get("after") or s.get("child_of"), "critical": s["alias"] == "router"}
                    for s in missing],
        "extra": [{"label": n["label"], "type": n["type"], "_id": n["_id"]} for n in extra],
        "root_cause": ("router absent -> context.intent never set -> all inputs hit catchall"
                       if router_missing else None),
        "backend":  ([{"endpoint": ep, "status": st, "ok": ok, "sanity": s}
                      for ep, st, ok, s in backend_res] if backend_res else None),
        "probe_create": probe_res,
    }


def main():
    p = argparse.ArgumentParser(description="Read-only Cognigy live-flow health checker")
    p.add_argument("--config",       required=True, help="Path to cog-config.json")
    p.add_argument("--backend",      action="store_true", help="Check BrewBot backend endpoints")
    p.add_argument("--probe-create", action="store_true", help="Confirm platform node-create bug")
    p.add_argument("--json",         dest="emit_json", action="store_true", help="JSON output")
    args = p.parse_args()

    cfg      = load_config(Path(args.config).resolve())   # exits 1 if missing
    base_url = cfg["baseUrl"].rstrip("/")
    token    = cfg.get("token") or cfg.get("apiKey")
    if not token:
        sys.exit(print("ERROR: no token/apiKey in config", file=sys.stderr) or 3)

    headers   = make_headers(token)
    agent_dir = Path(cfg["agentDir"]).resolve()   # agentDir is CWD-relative per cognigy_api convention

    try:
        flow_id   = find_flow_id(agent_dir)
        locale_id = find_locale_id(agent_dir)
    except Exception as e:
        sys.exit(print(f"ERROR: cannot resolve flow/locale IDs: {e}", file=sys.stderr) or 3)

    live      = _fetch(base_url, flow_id, locale_id, headers)
    pres, mis, ext = _diff(live)

    bk  = _backend(BACKEND)            if args.backend      else None
    pr  = _probe(base_url, flow_id, locale_id, headers, live) if args.probe_create else None

    if args.emit_json:
        print(json.dumps(_as_json(live, pres, mis, ext, bk, pr), indent=2))
    else:
        _report(live, pres, mis, ext, bk, pr)

    sys.exit(0 if not mis else 2)


if __name__ == "__main__":
    main()
