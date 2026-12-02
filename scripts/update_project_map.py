#!/usr/bin/env python3
"""Build a searchable code/navigation map for the Kufi Bot repository."""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
FEATURES_FILE = DOCS / "FEATURE_ROUTES.json"
MODULE_INDEX_FILE = DOCS / "MODULE_INDEX.json"
PROJECT_MAP_FILE = DOCS / "PROJECT_MAP.md"
DEPENDENCIES_FILE = DOCS / "DEPENDENCIES.md"
EXCLUDED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "dist", "build"}


def module_name(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def discover_python_files() -> list[Path]:
    result: list[Path] = []
    for path in ROOT.rglob("*.py"):
        rel_parts = path.relative_to(ROOT).parts
        if any(part in EXCLUDED_DIRS for part in rel_parts):
            continue
        result.append(path)
    return sorted(result)


def local_import_name(name: str, known_modules: set[str]) -> str | None:
    if not name:
        return None
    if name in known_modules:
        return name
    candidates = [m for m in known_modules if name.startswith(m + ".")]
    if candidates:
        return max(candidates, key=len)
    return None


def collect_file(path: Path, known_modules: set[str]) -> dict[str, Any]:
    rel_path = path.relative_to(ROOT).as_posix()
    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source, filename=rel_path)
        parse_error = None
    except SyntaxError as exc:
        tree = ast.Module(body=[], type_ignores=[])
        parse_error = f"{exc.msg} at line {exc.lineno}"

    symbols: list[dict[str, Any]] = []
    routes: list[dict[str, Any]] = []
    imports: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind = "class" if isinstance(node, ast.ClassDef) else (
                "async_function" if isinstance(node, ast.AsyncFunctionDef) else "function"
            )
            symbols.append({"name": node.name, "kind": kind, "line": node.lineno})
            for dec in node.decorator_list:
                rendered = ast.unparse(dec)
                if "callback_query" in rendered or ".message" in rendered:
                    routes.append({
                        "handler": node.name,
                        "line": node.lineno,
                        "decorator": rendered[:240],
                    })
        elif isinstance(node, ast.Import):
            for alias in node.names:
                local = local_import_name(alias.name, known_modules)
                if local:
                    imports.add(local)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                package = module_name(path.parent / "__init__.py") if (path.parent / "__init__.py").exists() else module_name(path)
                package_parts = package.split(".") if package else []
                if node.level > 1:
                    package_parts = package_parts[: max(0, len(package_parts) - node.level + 1)]
                base = ".".join(package_parts + ([base] if base else []))
            local = local_import_name(base, known_modules)
            if local and local != module_name(path):
                imports.add(local)

    return {
        "path": rel_path,
        "module": module_name(path),
        "docstring": ast.get_docstring(tree) or "",
        "symbols": symbols,
        "routes": routes,
        "imports": sorted(imports),
        "parse_error": parse_error,
    }


def load_features() -> dict[str, Any]:
    if not FEATURES_FILE.exists():
        return {"features": []}
    return json.loads(FEATURES_FILE.read_text(encoding="utf-8"))



def validate_feature_routes(features: dict[str, Any]) -> list[str]:
    """Return missing or duplicate feature-route references before generating maps."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    for feature in features.get("features", []):
        feature_id = str(feature.get("id") or "").strip()
        if not feature_id:
            errors.append("Feature route without id")
        elif feature_id in seen_ids:
            errors.append(f"Duplicate feature route id: {feature_id}")
        seen_ids.add(feature_id)
        for field in ("files", "tests"):
            for relative_path in feature.get(field, []):
                candidate = ROOT / relative_path
                if not candidate.exists():
                    errors.append(
                        f"{feature_id or '<unknown>'}: {field} path does not exist: {relative_path}"
                    )
    return errors


def generate_module_index(records: list[dict[str, Any]]) -> None:
    payload = {
        "schema_version": 1,
        "purpose": "Generated index. Do not edit by hand; run python scripts/update_project_map.py.",
        "modules": records,
    }
    MODULE_INDEX_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def generate_project_map(records: list[dict[str, Any]], features: dict[str, Any]) -> None:
    files = {item["path"]: item for item in records}
    lines = [
        "# Карта проекта Kufi Bot",
        "",
        "> Автоматически обновляемый индекс. Источник истины — код; генератор: `scripts/update_project_map.py`.",
        "",
        "## Быстрый вход",
        "",
        "| Нужно найти | Начать с | Следующие узлы |",
        "|---|---|---|",
        "| Точка входа / запуск | `main.py` | `handlers/__init__.py`, `poller.py`, `payments/webhook_server.py` |",
        "| Любая кнопка / экран | `bot_ui.py` + `handlers/nav.py` | специализированный handler и `tests/` |",
        "| Поиск / рассылка | `poller.py` | `marketplace/`, `user_matching.py`, `filters.py`, `db.py` |",
        "| Источник объявлений | `marketplace/registry.py` | адаптер площадки + `*_fetch.py` |",
        "| Схема / запрос БД | `db.py` | `config.py`, тест `tests/test_db_geo.py` или тематический тест |",
        "| Настройка / BotHost | `config.py`, `.env.example` | `README.md`, `main.py` |",
        "",
        "## Функциональные маршруты",
        "",
    ]
    for feature in features.get("features", []):
        title = feature.get("title", feature.get("id", "feature"))
        lines.append(f"### {title}")
        lines.append("")
        lines.append("Файлы: " + ", ".join(f"`{p}`" for p in feature.get("files", [])) + ".")
        if feature.get("symbols"):
            lines.append("Символы: " + ", ".join(f"`{x}`" for x in feature["symbols"]) + ".")
        if feature.get("tests"):
            lines.append("Проверки: " + ", ".join(f"`{x}`" for x in feature["tests"]) + ".")
        lines.append("")

    lines.extend([
        "## Каталог модулей",
        "",
        "| Путь | Назначение | Основные символы |",
        "|---|---|---|",
    ])
    for item in records:
        path = item["path"]
        desc = (item.get("docstring") or "").replace("|", "\\|").replace("\n", " ").strip()
        if not desc:
            desc = "см. функциональные маршруты выше"
        symbols = ", ".join(s["name"] for s in item["symbols"][:8]) or "—"
        lines.append(f"| `{path}` | {desc} | `{symbols}` |")
    lines.extend([
        "",
        "## Машиночитаемые индексы",
        "",
        "- `MODULE_INDEX.json` — Python-модули, символы, обработчики Telegram и локальные импорты.",
        "- `FEATURE_ROUTES.json` — маршруты от пользовательских задач к файлам и тестам.",
        "- `DEPENDENCIES.md` — зависимости между модулями.",
        "- `ROUTER_RULES.md` — обязательный алгоритм поиска и изменения кода.",
        "",
    ])
    PROJECT_MAP_FILE.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def generate_dependencies(records: list[dict[str, Any]]) -> None:
    lines = [
        "# Зависимости модулей",
        "",
        "> Генерируется из локальных Python-imports. Динамические импорты и зависимости через данные/БД могут отсутствовать.",
        "",
    ]
    for item in records:
        if not item["imports"]:
            continue
        lines.append(f"## `{item['path']}`")
        lines.append("")
        lines.append("Зависит от: " + ", ".join(f"`{x}`" for x in item["imports"]) + ".")
        if item["routes"]:
            lines.append("Обработчики Telegram:")
            for route in item["routes"]:
                lines.append(f"- `{route['handler']}` (строка {route['line']}): `{route['decorator']}`")
        lines.append("")
    DEPENDENCIES_FILE.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def build() -> list[dict[str, Any]]:
    paths = discover_python_files()
    known_modules = {module_name(path) for path in paths}
    records = [collect_file(path, known_modules) for path in paths]
    records.sort(key=lambda item: item["path"])
    features = load_features()
    route_errors = validate_feature_routes(features)
    if route_errors:
        raise SystemExit("Feature route validation failed:\n" + "\n".join(route_errors))
    generate_module_index(records)
    generate_project_map(records, features)
    generate_dependencies(records)
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if generated maps are stale")
    args = parser.parse_args()
    if args.check:
        before = {
            p: p.read_bytes() if p.exists() else None
            for p in (MODULE_INDEX_FILE, PROJECT_MAP_FILE, DEPENDENCIES_FILE)
        }
        records = build()
        changed = [p.relative_to(ROOT).as_posix() for p, content in before.items() if p.read_bytes() != content]
        if changed:
            print("Project map is stale:")
            print("\n".join(f"- {p}" for p in changed))
            return 1
        print(f"Project map is up to date ({len(records)} Python modules).")
        return 0
    records = build()
    print(f"Updated project map for {len(records)} Python modules.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
