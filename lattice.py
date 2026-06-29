"""BrewBot LDD lattice — the dependency graph is the spec."""
from collections import defaultdict, deque
from pathlib import Path

LATTICE = {
    # L0 — data backends (no deps)
    "mock_data":        [],
    "airtable_client":  [],
    # L1 — server layer
    "mcp_server":       ["airtable_client"],
    # L1 — guardrail (pure logic, depends on mcp_server for log_decision)
    "guardrail":        ["mcp_server"],
    # L2 — functional nodes
    "idv_node":         ["guardrail"],
    "faq_node":         ["guardrail"],  # Deterministic keyword matching in Router Code (not Knowledge-AI)
    "lang_switch":      ["guardrail"],
    "workshop_finder":  ["guardrail"],
    # L3 — privileged nodes (require IDV)
    "order_node":       ["idv_node"],
    "rma_node":         ["order_node"],
    # L4 — xApp form (Cognigy-native; wraps rma_node with product-selection UI)
    "xapp_node":        ["rma_node"],
    # L5 — graph (top, @wip — Cognigy E2E, manually verified)
    "graph":            ["idv_node", "faq_node", "order_node", "xapp_node", "lang_switch", "workshop_finder"],
    # L5b — demo tooling (depends on backend only, not Cognigy flow)
    "teleprompter":     ["mcp_server"],
    # L6 — CI/CD pipeline (parallel to teleprompter)
    "cicd":             ["mcp_server"],
    # L6 — live update demo (needs both CI/CD and teleprompter)
    "live_update":      ["cicd", "teleprompter"],
}

CONSTRAINTS = {
    "mock_data":        {"allowed_imports": []},
    "airtable_client":  {"allowed_imports": ["pyairtable", "httpx"]},
    "mcp_server":       {"allowed_imports": ["airtable_client", "fastapi", "pydantic"]},
    "guardrail":        {"allowed_imports": ["mcp_server"]},
    "idv_node":         {"allowed_imports": ["guardrail", "mcp_server"]},
    "faq_node":         {"allowed_imports": ["guardrail"]},
    "lang_switch":      {"allowed_imports": ["guardrail"]},
    "workshop_finder":  {"allowed_imports": ["guardrail"]},
    "order_node":       {"allowed_imports": ["idv_node", "mcp_server"]},
    "rma_node":         {"allowed_imports": ["order_node", "mcp_server"]},
    "xapp_node":        {"allowed_imports": ["rma_node", "mcp_server"]},
    "graph":            {"allowed_imports": ["idv_node", "faq_node", "order_node", "xapp_node", "lang_switch", "workshop_finder"]},
    "teleprompter":     {"allowed_imports": []},
    "cicd":             {"allowed_imports": []},
    "live_update":      {"allowed_imports": ["cicd", "teleprompter"]},
}

STATUS_FILE_PATTERN = ".ldd/{node}.status"


def get_build_order(lattice: dict) -> list[str]:
    in_degree: dict[str, int] = defaultdict(int)
    adj: dict[str, list[str]] = defaultdict(list)
    for node, deps in lattice.items():
        for dep in deps:
            adj[dep].append(node)
            in_degree[node] += 1
    queue = deque(n for n in lattice if in_degree[n] == 0)
    order: list[str] = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for neighbor in adj[node]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
    return order


def get_dependents(node: str, lattice: dict) -> set[str]:
    """Return all nodes that transitively depend ON node (i.e. node is in their dep chain)."""
    adj: dict[str, list[str]] = defaultdict(list)
    for n, deps in lattice.items():
        for dep in deps:
            adj[dep].append(n)
    visited: set[str] = set()
    queue = deque([node])
    while queue:
        cur = queue.popleft()
        for dependent in adj[cur]:
            if dependent not in visited:
                visited.add(dependent)
                queue.append(dependent)
    return visited


def _read_status(node: str) -> str:
    p = Path(STATUS_FILE_PATTERN.format(node=node))
    return p.read_text().strip() if p.exists() else "UNBUILT"


if __name__ == "__main__":
    order = get_build_order(LATTICE)
    statuses = {n: _read_status(n) for n in LATTICE}
    print("BrewBot LDD Lattice — Build Order\n" + "=" * 40)
    for node in order:
        s = statuses[node]
        deps_ok = all(statuses[d] == "GREEN" for d in LATTICE[node])
        effective = s if s == "GREEN" else ("INVALID" if not deps_ok and s == "RED" else s)
        print(f"  {effective:8s}  {node}")
    green = sum(1 for s in statuses.values() if s == "GREEN")
    print(f"\n{green}/{len(LATTICE)} GREEN")
