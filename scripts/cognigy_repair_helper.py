#!/usr/bin/env python3
"""
cognigy_repair_helper.py — Manual-repair runbook for missing BrewBot flow nodes.

Node-create via REST is broken on this trial (POST /chart/nodes → 500/1003 for all auth).
This script diffs FLOW_SPEC against the live flow, then emits an exact ordered runbook
so the human can add each missing node by hand in the Cognigy flow editor.

Usage:
    python3 scripts/cognigy_repair_helper.py --config <path> [--write-files] [--offline]

Flags:
    --config      Path to cog-config.json (required)
    --write-files Write paste-ready bodies to cognigy/dsl/repair/ (one file per missing node)
    --offline     Skip live API fetch; treat ALL FLOW_SPEC nodes as missing (useful for testing)
"""

import argparse
import json
import re
import sys
from pathlib import Path

# Make sure sibling modules in scripts/ are importable regardless of cwd
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cognigy_api import (
    COGNIGY_API_TIMEOUT,
    find_flow_id,
    find_locale_id,
    get_live_nodes,
    load_config,
    make_headers,
)
from cognigy_flow_spec import FLOW_SPEC

# Nodes Cognigy auto-creates; never in FLOW_SPEC
_BUILTIN_LABELS: set[str] = {"Start", "End Node"}

# alias → label lookup built from FLOW_SPEC (plus builtins for placement descriptions)
_ALIAS_LABEL: dict[str, str] = {s["alias"]: s["label"] for s in FLOW_SPEC}
_ALIAS_LABEL.update({"start": "Start", "end": "End Node"})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _slug(label: str) -> str:
    """Filesystem-safe label slug: non-alphanum runs → underscores."""
    return re.sub(r"[^a-zA-Z0-9]+", "_", label).strip("_")


def _placement(spec: dict) -> str:
    parts = []
    if spec.get("after"):
        parts.append(f"after '{_ALIAS_LABEL.get(spec['after'], spec['after'])}'")
    if spec.get("child_of"):
        parts.append(f"as child of '{_ALIAS_LABEL.get(spec['child_of'], spec['child_of'])}'")
    return " / ".join(parts) if parts else "(no placement hint — consult FLOW_SPEC)"


def _emit_step(
    idx: int,
    spec: dict,
    write_files: bool,
    repair_dir: Path,
) -> list[str]:
    """Return printable lines for one step; optionally write paste file."""
    node_type = spec["type"]
    label = spec["label"]
    config = spec.get("config", {})
    lines: list[str] = []
    paste_path: Path | None = None

    lines.append(f"\nStep {idx}: ADD {node_type} node labelled '{label}'")
    lines.append(f"  placement : {_placement(spec)}")

    if node_type == "code":
        code: str = config.get("code", "")
        lines.append("  action    : Open node → Code editor → paste the following:")
        lines.append("  " + "─" * 62)
        for cl in code.splitlines():
            lines.append("  " + cl)
        lines.append("  " + "─" * 62)
        if write_files:
            fname = f"{idx:02d}_{_slug(label)}.js"
            paste_path = repair_dir / fname
            paste_path.write_text(code)

    elif node_type == "httpRequest":
        lines.append(f"  method    : {config.get('type', 'GET')}")
        lines.append(f"  url       : {config.get('url', '')}")
        pj = config.get("payloadJSON", "{}")
        if pj and pj.strip() not in ("{}", ""):
            lines.append(f"  body/JSON : {pj}")
        lines.append(f"  store in  : context  contextKey={config.get('contextKey', '')}")
        if write_files:
            fname = f"{idx:02d}_{_slug(label)}.json"
            paste_path = repair_dir / fname
            paste_path.write_text(json.dumps(config, indent=2))

    elif node_type == "switch":
        sw = config.get("switch", {})
        lines.append(f"  switch type : {sw.get('type', 'cognigyScript')}")
        lines.append(f"  operator    : {sw.get('operator', '')}")
        if write_files:
            fname = f"{idx:02d}_{_slug(label)}.json"
            paste_path = repair_dir / fname
            paste_path.write_text(json.dumps(config, indent=2))

    elif node_type == "case":
        lines.append(f"  case value : {config.get('case', {}).get('value', '')}")

    elif node_type == "default":
        lines.append("  (Default branch — no extra config; just add under the Lookup switch)")

    elif node_type == "goTo":
        fn = config.get("flowNode", {})
        lines.append(f"  target flow referenceId : {fn.get('flow', '')}")
        lines.append(f"  target node _id         : {fn.get('node', '')}")
        lines.append(f"  executionMode           : {config.get('executionMode', 'continue')}")
        if write_files:
            fname = f"{idx:02d}_{_slug(label)}.json"
            paste_path = repair_dir / fname
            paste_path.write_text(json.dumps(config, indent=2))

    elif node_type == "setHTMLAppState":
        body: str = config.get("body", "")
        lines.append(f"  mode          : {config.get('mode', 'body')}")
        lines.append(f"  HTML body     : {len(body)} chars — see paste file for full content")
        lines.append(f"  waitForInput  : {config.get('waitForInput', True)}")
        lines.append(f"  autoOpen      : {config.get('autoOpen', True)}")
        lines.append(f"  closeOnSubmit : {config.get('closeOnSubmit', True)}")
        if write_files:
            fname = f"{idx:02d}_{_slug(label)}.html"
            paste_path = repair_dir / fname
            paste_path.write_text(body)

    elif node_type == "initAppSession":
        lines.append("  No extra config — add the node, no settings needed.")

    else:
        lines.append(f"  config : {json.dumps(config)}")
        if write_files:
            fname = f"{idx:02d}_{_slug(label)}.json"
            paste_path = repair_dir / fname
            paste_path.write_text(json.dumps(config, indent=2))

    if paste_path:
        lines.append(f"  paste file : {paste_path}")

    return lines


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate ordered manual-repair runbook for missing BrewBot flow nodes."
    )
    parser.add_argument("--config", required=True, help="Path to cog-config.json")
    parser.add_argument(
        "--write-files",
        action="store_true",
        help="Write paste-ready bodies to cognigy/dsl/repair/",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Skip live API fetch; treat all FLOW_SPEC nodes as missing (for testing)",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    base_url = cfg["baseUrl"].rstrip("/")
    token = cfg.get("token") or cfg.get("apiKey")
    headers = make_headers(token)
    agent_dir = Path(cfg["agentDir"])

    # Resolve relative agentDir: try cwd first (matches how cognigy_api tools work),
    # then fall back to config file's directory.
    if not agent_dir.is_absolute():
        cwd_resolved = (Path.cwd() / agent_dir).resolve()
        cfg_resolved = (Path(args.config).resolve().parent / agent_dir).resolve()
        if cwd_resolved.exists():
            agent_dir = cwd_resolved
        elif cfg_resolved.exists():
            agent_dir = cfg_resolved
        else:
            agent_dir = cwd_resolved  # let downstream give a useful error

    # repair dir lives two levels above scripts/
    brewbot_root = Path(__file__).resolve().parent.parent
    repair_dir = brewbot_root / "cognigy" / "dsl" / "repair"

    if args.write_files:
        repair_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Fetch live nodes
    # ------------------------------------------------------------------
    live_labels: set[str] = set()
    if args.offline:
        print("[offline] Skipping API fetch — all FLOW_SPEC nodes treated as missing.")
    else:
        try:
            flow_id = find_flow_id(agent_dir)
            locale_id = find_locale_id(agent_dir)
            live_nodes = get_live_nodes(base_url, flow_id, locale_id, headers)
            live_labels = {n.get("label", "") for n in live_nodes.values()}
            spec_count = len(FLOW_SPEC)
            builtin_count = len(_BUILTIN_LABELS)
            print(f"Live flow   : {len(live_nodes)} nodes")
            print(f"FLOW_SPEC   : {spec_count} nodes + {builtin_count} builtins = {spec_count + builtin_count} expected total")
        except Exception as exc:
            print(f"ERROR fetching live nodes: {exc}", file=sys.stderr)
            sys.exit(1)

    # Compute missing in FLOW_SPEC order (already dependency-ordered)
    missing = [s for s in FLOW_SPEC if s["label"] not in live_labels]

    if not missing:
        print("\nAll FLOW_SPEC nodes are present in the live flow. Nothing to repair.")
        return

    # ------------------------------------------------------------------
    # Emit runbook
    # ------------------------------------------------------------------
    print(f"\n{'=' * 66}")
    print("  BREWBOT FLOW — MANUAL REPAIR RUNBOOK")
    print(f"{'=' * 66}")
    print(
        "\nPLATFORM BUG: POST /new/v2.0/flows/{id}/chart/nodes → 500/1003 for ALL auth.\n"
        "Nodes cannot be created via REST. Use the Cognigy flow editor UI instead.\n"
        "Add each node in the ORDER listed below; the dependency chain depends on it.\n"
    )

    written_files: list[str] = []
    for idx, spec in enumerate(missing, start=1):
        step_lines = _emit_step(idx, spec, args.write_files, repair_dir)
        for line in step_lines:
            print(line)
        for line in step_lines:
            if "paste file :" in line:
                written_files.append(line.split("paste file :")[-1].strip())

    total_spec = len(FLOW_SPEC) + len(_BUILTIN_LABELS)
    print(f"\n{'=' * 66}")
    print(f"SUMMARY: {len(missing)} node(s) to add manually.")
    print(f"After adding all nodes, run:")
    print(f"  python3 scripts/cognigy_flow_doctor.py --config {args.config}")
    print(f"to confirm {total_spec}/{total_spec} nodes present.")

    if args.write_files:
        if written_files:
            print(f"\nPaste files written to: {repair_dir}/")
            for fp in written_files:
                print(f"  {fp}")
        else:
            print(f"\n(No paste files written — only case/default/initAppSession nodes were missing.)")


if __name__ == "__main__":
    main()
