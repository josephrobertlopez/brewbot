#!/usr/bin/env python3
"""Generic PDA/CFG tree-operations engine for Cognigy flows."""

import argparse
import importlib.util
import sys
from pathlib import Path

import requests

from cognigy_api import (
    COGNIGY_API_TIMEOUT, SERVER_FIELDS,
    create_node, find_flow_id, find_locale_id, get_live_nodes,
    load_config, make_headers, move_node, patch_node, wire_next,
)

NODE_GRAMMAR = {
    "switch_types": ["switch"],
    "branch_types": ["case", "default"],
    "leaf_types": ["code", "httpRequest", "goTo", "initAppSession", "setHTMLAppState"],
}

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_spec(args):
    if getattr(args, "spec", None):
        s = importlib.util.spec_from_file_location("_flow_spec", Path(args.spec).resolve())
        mod = importlib.util.module_from_spec(s)
        s.loader.exec_module(mod)
        return mod.FLOW_SPEC
    if getattr(args, "dsl", None):
        import cognigy_dsl  # lazy; absent when only --spec is used
        raw = cognigy_dsl.load_dsl(args.dsl)
        errs = cognigy_dsl.validate_pda(raw)
        if errs:
            for e in errs:
                print(f"DSL ERROR: {e}", file=sys.stderr)
            sys.exit(1)
        return cognigy_dsl.dsl_to_flow_spec(raw)
    print("Error: --spec or --dsl required", file=sys.stderr)
    sys.exit(1)


def _setup_api(args):
    """Return (base_url, flow_id, locale_id, headers) from config."""
    cfg = load_config(args.config)
    base_url = cfg["baseUrl"].rstrip("/")
    token = cfg.get("token") or cfg.get("apiKey")
    if not token:
        print("Error: no token/apiKey in config", file=sys.stderr)
        sys.exit(1)
    headers = make_headers(token)
    agent_dir = Path(cfg["agentDir"])
    return base_url, find_flow_id(agent_dir), find_locale_id(agent_dir), headers


def _live_safe(base_url, flow_id, locale_id, headers, dry_run):
    """get_live_nodes wrapped so offline dry-run returns {} without crashing."""
    if dry_run:
        try:
            return get_live_nodes(base_url, flow_id, locale_id, headers)
        except Exception:
            return {}
    return get_live_nodes(base_url, flow_id, locale_id, headers)


def _seed(live_nodes):
    """Return (alias_map, live_by_label) seeded with start/end from live nodes."""
    by_label = {n["label"]: n for n in live_nodes.values()}
    am = {
        "start": by_label["Start"]["_id"] if "Start" in by_label else "dry-run-start",
        "end":   by_label["End Node"]["_id"] if "End Node" in by_label else "dry-run-end",
    }
    return am, by_label


def _find(flow_spec, alias):
    return next((s for s in flow_spec if s["alias"] == alias), None)


def _live_id(alias, flow_spec, by_label):
    s = _find(flow_spec, alias)
    if s:
        live = by_label.get(s["label"])
        if live:
            return live["_id"]
    return f"dry-run-{alias}"


def _subtree(alias, flow_spec):
    result = [alias]
    for s in flow_spec:
        if s.get("child_of") == alias:
            result.extend(_subtree(s["alias"], flow_spec))
    return result


def delete_node(base_url, flow_id, node_id, headers, dry_run=False):
    """DELETE a single node from the flow chart."""
    print(f"  DELETE {node_id}")
    if dry_run:
        return
    url = f"{base_url}/new/v2.0/flows/{flow_id}/chart/nodes/{node_id}"
    r = requests.delete(url, headers=headers, timeout=COGNIGY_API_TIMEOUT)
    if r.status_code not in (200, 204):
        print(f"    WARN delete {r.status_code}: {r.text[:200]}", file=sys.stderr)
    r.raise_for_status()

# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_build(args):
    flow_spec = _load_spec(args)
    base_url, flow_id, locale_id, headers = _setup_api(args)
    dry_run = args.dry_run
    live_nodes = _live_safe(base_url, flow_id, locale_id, headers, dry_run)
    alias_map, by_label = _seed(live_nodes)
    print(f"Build plan: {len(flow_spec)} spec nodes, {len(live_nodes)} live nodes")

    print("\n=== PHASE 1: create-or-patch ===")
    for spec in flow_spec:
        alias, label, ntype = spec["alias"], spec["label"], spec["type"]
        config, after, child_of = spec.get("config", {}), spec.get("after"), spec.get("child_of")
        print(f"  {alias} ({ntype}, '{label}')")
        if label in by_label:
            node_id = by_label[label]["_id"]
            alias_map[alias] = node_id
            patch_node(base_url, flow_id, node_id, {"config": config}, headers,
                       locale_id=locale_id, dry_run=dry_run)
        else:
            payload = {"type": ntype, "label": label, "config": config}
            if after and after in alias_map:
                payload.update(mode="insertAfter", target=alias_map[after])
            elif child_of and child_of in alias_map:
                payload.update(mode="appendChild", target=alias_map[child_of])
            result = create_node(base_url, flow_id, locale_id, payload, headers, dry_run=dry_run)
            alias_map[alias] = result["_id"]

    print("\n=== PHASE 2: wire next-chains ===")
    for spec in flow_spec:
        alias, after = spec["alias"], spec.get("after")
        if after and alias in alias_map and after in alias_map:
            new_id = wire_next(base_url, flow_id, alias_map[alias], alias_map[after],
                               headers, dry_run=dry_run)
            alias_map[alias] = new_id  # cut+paste assigns new _id — keep alias_map current

    print("\n=== PHASE 3: move children ===")
    for spec in flow_spec:
        alias, child_of = spec["alias"], spec.get("child_of")
        if child_of and alias in alias_map and child_of in alias_map:
            move_node(base_url, flow_id, alias_map[alias], alias_map[child_of],
                      headers, dry_run=dry_run)

    print(f"\nDone. alias_map={len(alias_map)} entries.")
    if dry_run:
        print("[DRY-RUN] No actual changes made.")


def cmd_trim(args):
    flow_spec = _load_spec(args)
    base_url, flow_id, locale_id, headers = _setup_api(args)
    dry_run = args.dry_run
    live_nodes = _live_safe(base_url, flow_id, locale_id, headers, dry_run)
    alias_map, by_label = _seed(live_nodes)
    for spec in flow_spec:
        if spec["label"] in by_label:
            alias_map[spec["alias"]] = by_label[spec["label"]]["_id"]

    to_delete = []
    for alias in args.aliases:
        s = _find(flow_spec, alias)
        if s and s["type"] in NODE_GRAMMAR["switch_types"]:
            to_delete.extend(_subtree(alias, flow_spec))
        else:
            to_delete.append(alias)

    print(f"Trim plan: delete {to_delete}")
    for alias in to_delete:
        delete_node(base_url, flow_id, alias_map.get(alias, f"dry-run-{alias}"),
                    headers, dry_run=dry_run)
    if dry_run:
        print("[DRY-RUN] No actual changes made.")


def cmd_patch(args):
    flow_spec = _load_spec(args)
    base_url, flow_id, locale_id, headers = _setup_api(args)
    dry_run = args.dry_run
    live_nodes = _live_safe(base_url, flow_id, locale_id, headers, dry_run)
    by_label = {n["label"]: n for n in live_nodes.values()}

    for alias in args.aliases:
        s = _find(flow_spec, alias)
        if not s:
            raise ValueError(f"alias '{alias}' not found in spec")
        live = by_label.get(s["label"])
        if not live:
            if dry_run:
                print(f"  DRY-RUN: '{alias}' not in live flow — skipping type guard")
                continue
            raise ValueError(f"'{alias}' label '{s['label']}' not found in live flow")
        if live.get("type") != s["type"]:
            raise ValueError(f"Type mismatch '{alias}': live={live.get('type')!r} spec={s['type']!r}")
        print(f"  Patch '{alias}' ({s['type']}) id={live['_id']}")
        patch_node(base_url, flow_id, live["_id"], {"config": s.get("config", {})},
                   headers, locale_id=locale_id, dry_run=dry_run)
    if dry_run:
        print("[DRY-RUN] No actual changes made.")


def cmd_insert(args):
    flow_spec = _load_spec(args)
    base_url, flow_id, locale_id, headers = _setup_api(args)
    dry_run = args.dry_run

    after_spec = _find(flow_spec, args.after)
    if not after_spec:
        raise ValueError(f"--after alias '{args.after}' not found in spec")
    if after_spec["type"] not in NODE_GRAMMAR["leaf_types"]:
        raise ValueError(f"--after '{args.after}' type '{after_spec['type']}' is not a leaf type")

    live_nodes = _live_safe(base_url, flow_id, locale_id, headers, dry_run)
    by_label = {n["label"]: n for n in live_nodes.values()}
    after_live = by_label.get(after_spec["label"])
    after_id = after_live["_id"] if after_live else f"dry-run-{args.after}"

    s = _find(flow_spec, args.alias)
    ntype, label, config = (s["type"], s["label"], s.get("config", {})) if s else ("code", args.alias, {})

    print(f"Insert plan: '{args.alias}' ({ntype}) after '{args.after}' ({after_id})")
    result = create_node(base_url, flow_id, locale_id,
                         {"type": ntype, "label": label, "config": config,
                          "mode": "insertAfter", "target": after_id},
                         headers, dry_run=dry_run)
    new_id = wire_next(base_url, flow_id, result["_id"], after_id, headers, dry_run=dry_run)
    print(f"  Inserted '{args.alias}' final_id={new_id}")
    if dry_run:
        print("[DRY-RUN] No actual changes made.")


def cmd_append_case(args):
    flow_spec = _load_spec(args)
    base_url, flow_id, locale_id, headers = _setup_api(args)
    dry_run = args.dry_run

    parent_spec = _find(flow_spec, args.parent)
    if not parent_spec:
        raise ValueError(f"--parent alias '{args.parent}' not found in spec")
    if parent_spec["type"] not in NODE_GRAMMAR["switch_types"]:
        raise ValueError(f"--parent '{args.parent}' type '{parent_spec['type']}' is not a switch type")

    live_nodes = _live_safe(base_url, flow_id, locale_id, headers, dry_run)
    by_label = {n["label"]: n for n in live_nodes.values()}
    parent_live = by_label.get(parent_spec["label"])
    parent_id = parent_live["_id"] if parent_live else f"dry-run-{args.parent}"

    s = _find(flow_spec, args.alias)
    ntype, label, config = (s["type"], s["label"], s.get("config", {})) if s else ("case", args.alias, {})

    print(f"Append-case plan: '{args.alias}' ({ntype}) under '{args.parent}' ({parent_id})")
    result = create_node(base_url, flow_id, locale_id,
                         {"type": ntype, "label": label, "config": config,
                          "mode": "appendChild", "target": parent_id},
                         headers, dry_run=dry_run)
    move_node(base_url, flow_id, result["_id"], parent_id, headers, dry_run=dry_run)
    print(f"  Appended '{args.alias}' id={result['_id']} under '{args.parent}'")
    if dry_run:
        print("[DRY-RUN] No actual changes made.")


def cmd_wire(args):
    flow_spec = _load_spec(args)
    base_url, flow_id, locale_id, headers = _setup_api(args)
    dry_run = args.dry_run
    live_nodes = _live_safe(base_url, flow_id, locale_id, headers, dry_run)
    by_label = {n["label"]: n for n in live_nodes.values()}
    from_id = _live_id(args.from_alias, flow_spec, by_label)
    to_id   = _live_id(args.to_alias,   flow_spec, by_label)
    print(f"Wire plan: '{args.from_alias}' ({from_id}) → after '{args.to_alias}' ({to_id})")
    new_id = wire_next(base_url, flow_id, from_id, to_id, headers, dry_run=dry_run)
    print(f"  New id: {new_id}")
    if dry_run:
        print("[DRY-RUN] No actual changes made.")


def cmd_detach(args):
    flow_spec = _load_spec(args)
    base_url, flow_id, locale_id, headers = _setup_api(args)
    dry_run = args.dry_run

    s = _find(flow_spec, args.alias)
    if not s:
        raise ValueError(f"alias '{args.alias}' not found in spec")

    live_nodes = _live_safe(base_url, flow_id, locale_id, headers, dry_run)
    by_label = {n["label"]: n for n in live_nodes.values()}
    target_live = by_label.get(s["label"])
    target_id = target_live["_id"] if target_live else f"dry-run-{args.alias}"

    prev_node, next_id = None, None
    for n in live_nodes.values():
        if n.get("next") == target_id:
            prev_node = n
        if n["_id"] == target_id:
            next_id = n.get("next")

    print(f"Detach plan: '{args.alias}' ({target_id})")
    if prev_node and next_id:
        print(f"  Bridge: {prev_node['_id']} → {next_id}")
        new_id = wire_next(base_url, flow_id, next_id, prev_node["_id"], headers, dry_run=dry_run)
        print(f"  Bridged successor id={new_id}")
    delete_node(base_url, flow_id, target_id, headers, dry_run=dry_run)
    if dry_run:
        print("[DRY-RUN] No actual changes made.")


def cmd_simulate(args):
    if not getattr(args, "dsl", None):
        print("Error: simulate requires --dsl", file=sys.stderr)
        sys.exit(1)
    import cognigy_dsl  # lazy import
    raw = cognigy_dsl.load_dsl(args.dsl)
    errs = cognigy_dsl.validate_pda(raw)
    if errs:
        for e in errs:
            print(f"DSL ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    trace = cognigy_dsl.simulate(raw, args.text, {})
    for step in trace:
        print(f"  {step.get('state','?')} --({step.get('input','')})--> "
              f"{step.get('op','')} stack={step.get('stack',[])} -> {step.get('target','')}")
    print(f"RESULT: {trace[-1].get('target', 'none') if trace else 'none'}")

# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def _add_common(p):
    p.add_argument("--config", default="cog-config.json")
    p.add_argument("--dry-run", action="store_true")
    grp = p.add_mutually_exclusive_group()
    grp.add_argument("--spec", help="Path to flow_spec .py module")
    grp.add_argument("--dsl",  help="Path to DSL .yaml file")


def main():
    parser = argparse.ArgumentParser(description="Cognigy flow PDA/CFG tree engine")
    sub = parser.add_subparsers(dest="command", required=True)

    for name, func in [("build", cmd_build), ("trim", None), ("patch", None),
                       ("insert", None), ("append-case", None),
                       ("wire", None), ("detach", None), ("simulate", None)]:
        p = sub.add_parser(name)
        _add_common(p)
        p.set_defaults(func=func or globals()[f"cmd_{name.replace('-','_')}"])

    sub.choices["trim"].add_argument("aliases", nargs="+")
    sub.choices["patch"].add_argument("aliases", nargs="+")
    sub.choices["insert"].add_argument("alias")
    sub.choices["insert"].add_argument("--after", required=True)
    sub.choices["append-case"].add_argument("alias")
    sub.choices["append-case"].add_argument("--parent", required=True)
    sub.choices["wire"].add_argument("from_alias")
    sub.choices["wire"].add_argument("to_alias")
    sub.choices["detach"].add_argument("alias")
    sub.choices["simulate"].add_argument("text")

    args = parser.parse_args()
    try:
        args.func(args)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
