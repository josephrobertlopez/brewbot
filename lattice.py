"""BrewBot LDD lattice — the dependency graph is the spec."""
from collections import defaultdict, deque
from pathlib import Path

LATTICE = {
    "mock_data":   [],
    "mcp_server":  ["mock_data"],
    "guardrail":   ["mcp_server"],
    "idv_node":    ["guardrail"],
    "faq_node":    ["guardrail"],
    "order_node":  ["idv_node"],
    "rma_node":    ["order_node"],
    "lang_switch": ["guardrail"],
    "graph":       ["idv_node", "faq_node", "order_node", "rma_node", "lang_switch"],
}

CONSTRAINTS = {
    "mock_data":   {"allowed_imports": []},
    "mcp_server":  {"allowed_imports": ["mock_data", "fastapi", "pydantic"]},
    "guardrail":   {"allowed_imports": ["mcp_server"]},
    "idv_node":    {"allowed_imports": ["guardrail", "mcp_server"]},
    "faq_node":    {"allowed_imports": ["guardrail"]},
    "order_node":  {"allowed_imports": ["idv_node", "mcp_server"]},
    "rma_node":    {"allowed_imports": ["order_node", "mcp_server"]},
    "lang_switch": {"allowed_imports": ["guardrail"]},
    "graph":       {"allowed_imports": ["idv_node", "faq_node", "order_node", "rma_node", "lang_switch"]},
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
