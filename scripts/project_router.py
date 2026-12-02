#!/usr/bin/env python3
"""Find relevant Kufi Bot files using the generated feature and module maps."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEATURES_FILE = ROOT / "docs" / "FEATURE_ROUTES.json"
MODULE_INDEX_FILE = ROOT / "docs" / "MODULE_INDEX.json"


def tokens(value: str) -> set[str]:
    return {x for x in re.findall(r"[a-zа-яё0-9_./-]+", value.lower()) if len(x) > 1}


def score(query: set[str], text: str) -> int:
    values = tokens(text)
    if not query or not values:
        return 0
    return sum(3 if token in values else 1 for token in query if any(token in value for value in values))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="+", help="task, button, module or feature")
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    query_text = " ".join(args.query)
    query_tokens = tokens(query_text)
    if not MODULE_INDEX_FILE.exists():
        raise SystemExit("Index missing. Run: python scripts/update_project_map.py")
    module_data = json.loads(MODULE_INDEX_FILE.read_text(encoding="utf-8"))
    feature_data = json.loads(FEATURES_FILE.read_text(encoding="utf-8"))

    feature_hits = []
    for feature in feature_data.get("features", []):
        content = " ".join([
            feature.get("title", ""),
            " ".join(feature.get("terms", [])),
            " ".join(feature.get("files", [])),
            " ".join(feature.get("symbols", [])),
        ])
        points = score(query_tokens, content)
        if points:
            feature_hits.append((points, feature))
    feature_hits.sort(key=lambda item: (-item[0], item[1].get("title", "")))

    module_hits = []
    for module in module_data.get("modules", []):
        symbols = " ".join(item["name"] for item in module.get("symbols", []))
        imports = " ".join(module.get("imports", []))
        content = " ".join([module["path"], module.get("docstring", ""), symbols, imports])
        points = score(query_tokens, content)
        if points:
            module_hits.append((points, module))
    module_hits.sort(key=lambda item: (-item[0], item[1]["path"]))

    print(f"ROUTE: {query_text}")
    print("\nFEATURE ROUTES")
    for points, feature in feature_hits[: args.limit]:
        print(f"\n[{points}] {feature['title']} ({feature['id']})")
        for path in feature.get("files", []):
            print(f"  - {path}")
        if feature.get("symbols"):
            print("  symbols: " + ", ".join(feature["symbols"]))
        if feature.get("tests"):
            print("  tests: " + ", ".join(feature["tests"]))

    print("\nMODULE MATCHES")
    for points, module in module_hits[: args.limit]:
        symbols = ", ".join(x["name"] for x in module.get("symbols", [])[:10])
        print(f"[{points}] {module['path']} — {module.get('docstring') or 'no module docstring'}")
        if symbols:
            print(f"  symbols: {symbols}")
        if module.get("imports"):
            print("  imports: " + ", ".join(module["imports"][:10]))
    if not feature_hits and not module_hits:
        print("No direct match. Try a module name, Telegram callback name or shorter keywords.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
