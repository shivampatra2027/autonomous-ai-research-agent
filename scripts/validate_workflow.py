#!/usr/bin/env python3
"""Static validator for exported n8n workflow JSON files.

Checks structural integrity, RAG ingestion/retrieval parity, graph hygiene,
expression references, and accidental secret leaks without needing Docker.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

WORKFLOW_PATH = Path("workflows/research-agent.json")

SECRET_PATTERNS = [
    (re.compile(r"gsk_[A-Za-z0-9]{20,}"), "Possible Groq API key"),
    (re.compile(r"AIza[0-9A-Za-z\-_]{30,}"), "Possible Google API key"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "Possible OpenAI/API key"),
    (re.compile(r"ghp_[A-Za-z0-9]{30,}"), "Possible GitHub token"),
]


def find_cycles(edges: dict[str, list[str]]) -> list[list[str]]:
    visited: set[str] = set()
    stack: set[str] = set()
    path: list[str] = []
    cycles: list[list[str]] = []

    def dfs(node: str) -> None:
        visited.add(node)
        stack.add(node)
        path.append(node)
        for nxt in edges.get(node, []):
            if nxt not in visited:
                dfs(nxt)
            elif nxt in stack:
                idx = path.index(nxt)
                cycles.append(path[idx:] + [nxt])
        path.pop()
        stack.remove(node)

    for n in edges:
        if n not in visited:
            dfs(n)
    return cycles


def validate(path: Path) -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if not path.exists():
        print(f"ERROR: Workflow file not found: {path}")
        return 1

    raw_text = path.read_text(encoding="utf-8")
    for pattern, label in SECRET_PATTERNS:
        if pattern.search(raw_text):
            errors.append(f"Secret scan failed: {label} detected in {path}")

    try:
        wf = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {path}: {exc}")
        return 1

    nodes = wf.get("nodes", [])
    conns = wf.get("connections", {})
    node_names = {n["name"] for n in nodes}
    nodes_by_name = {n["name"]: n for n in nodes}

    if not nodes:
        errors.append("Workflow has no nodes.")

    # 1. Unique node names
    if len(node_names) != len(nodes):
        errors.append("Duplicate node names detected.")

    # 2. All connection endpoints exist
    main_edges: dict[str, list[str]] = {}
    for src, ctypes in conns.items():
        if src not in node_names:
            errors.append(f"Connection source '{src}' does not match any node.")
        for ctype, branches in ctypes.items():
            for branch in branches:
                for edge in branch:
                    tgt = edge["node"]
                    if tgt not in node_names:
                        errors.append(f"Connection target '{tgt}' (from '{src}') does not match any node.")
                    if ctype == "main":
                        main_edges.setdefault(src, []).append(tgt)

    # 3. Cycle check on main execution graph (catches accidental infinite loops)
    cycles = find_cycles(main_edges)
    for cyc in cycles:
        errors.append(f"Cycle detected in main execution graph: {' -> '.join(cyc)}")

    # 4. RAG parity check: forbid in-memory vector stores and require matching Qdrant collections
    qdrant_collections: dict[str, str] = {}
    for n in nodes:
        ntype = n.get("type", "")
        if ntype == "@n8n/n8n-nodes-langchain.vectorStoreInMemory":
            errors.append(f"Node '{n['name']}' uses volatile vectorStoreInMemory instead of persistent Qdrant.")
        if ntype == "@n8n/n8n-nodes-langchain.vectorStoreQdrant":
            col = (
                n.get("parameters", {})
                .get("qdrantCollection", {})
                .get("value")
            )
            mode = n.get("parameters", {}).get("mode", "")
            qdrant_collections[n["name"]] = f"{col} (mode={mode})"

    unique_cols = {v.split(" (")[0] for v in qdrant_collections.values()}
    if len(qdrant_collections) < 2:
        warnings.append(f"Expected both ingestion and retrieval Qdrant nodes; found: {qdrant_collections}")
    elif len(unique_cols) > 1:
        errors.append(f"Qdrant collection mismatch across nodes: {qdrant_collections}")

    # 5. Check $('NodeName') expression references point to real nodes
    ref_pattern = re.compile(r"""\$\(['"]([^'"]+)['"]\)""")
    for n in nodes:
        blob = json.dumps(n.get("parameters", {}))
        for ref in ref_pattern.findall(blob):
            if ref not in node_names:
                errors.append(f"Node '{n['name']}' references missing node '{ref}'.")

    # 6. Switch branch check: warn/error if any defined rule output is unconnected
    for n in nodes:
        if n.get("type") == "n8n-nodes-base.switch":
            rules = n.get("parameters", {}).get("rules", {}).get("values", [])
            branches = conns.get(n["name"], {}).get("main", [])
            for idx in range(len(rules)):
                if idx >= len(branches) or not branches[idx]:
                    errors.append(f"Switch node '{n['name']}' output branch {idx} is unconnected.")

    # 7. Ensure Wait node has Reviewer Notes if any downstream node reads it
    wait_node = nodes_by_name.get("Wait")
    if wait_node:
        field_labels = {
            f.get("fieldLabel")
            for f in wait_node.get("parameters", {}).get("formFields", {}).get("values", [])
        }
        if "Reviewer Notes" in raw_text and "Reviewer Notes" not in field_labels:
            errors.append("Workflow reads 'Reviewer Notes' but Wait form does not define that field.")

    # 8. Basic hygiene checks
    if wf.get("active") is True:
        warnings.append("Workflow JSON has active=true; safer to export active=false for public templates.")

    print(f"Validated {path}: {len(nodes)} nodes, {len(qdrant_collections)} Qdrant node(s) -> {qdrant_collections}")
    for w in warnings:
        print(f"  WARN:  {w}")
    for e in errors:
        print(f"  ERROR: {e}")

    if errors:
        print(f"\nFAILED with {len(errors)} error(s).")
        return 1

    print("\nPASSED: All structural, RAG parity, graph, and secret checks succeeded.")
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else WORKFLOW_PATH
    raise SystemExit(validate(target))
