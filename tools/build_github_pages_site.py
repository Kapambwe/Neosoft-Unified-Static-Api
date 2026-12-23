"""Materialize gateway-shaped fixture responses as GitHub Pages files."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SITE = ROOT / "site"
DEFAULT_OUTPUT = ROOT / "site-github-pages"


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def safe_target(root: Path, relative: str) -> Path:
    target = (root / relative).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError(f"Unsafe output path: {relative}")
    return target


def route_file_path(route_path: str) -> str:
    """Use Pages pretty-URL index files, including for routes with nested children."""
    return route_path.lstrip("/").rstrip("/") + "/index.html"


def materialize(output: Path) -> dict[str, Any]:
    if not (SOURCE_SITE / "route-catalog.json").is_file():
        raise FileNotFoundError("Run tools/build_site.py build before GitHub Pages materialization.")

    catalog = read_json(SOURCE_SITE / "route-catalog.json")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    (output / ".nojekyll").write_text("", encoding="utf-8")
    for name in ("index.html", "robots.txt"):
        source = SOURCE_SITE / name
        if source.is_file():
            shutil.copyfile(source, output / name)
    shutil.copyfile(SOURCE_SITE / "route-catalog.json", output / "route-catalog.json")

    api_routes: list[dict[str, Any]] = []
    expanded_routes: list[dict[str, Any]] = []
    unsupported_templates: list[dict[str, str]] = []
    unsupported_methods: list[dict[str, str]] = []

    for route in catalog["routes"]:
        method = route["method"].upper()
        template = route["path"]
        if method != "GET":
            unsupported_methods.append({"method": method, "path": template, "reason": "GitHub Pages serves static GET files and cannot execute POST handlers."})
            continue

        if "{" not in template:
            fixture = SOURCE_SITE / "fixtures" / route["fixture"]
            if not fixture.is_file():
                raise FileNotFoundError(f"Route fixture not found: {route['fixture']}")
            output_file = route_file_path(template)
            target = safe_target(output, output_file)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fixture, target)
            api_routes.append({"method": method, "path": template, "file": output_file, "contentType": route.get("contentType", "application/json")})
            continue

        expansion = route.get("staticExpansion")
        if expansion:
            collection_path = SOURCE_SITE / "fixtures" / catalog["fixtureSet"] / expansion["collectionFixture"]
            collection = read_json(collection_path)
            values = collection.get(expansion["collectionProperty"], [])
            parameter = expansion["parameter"]
            key_property = expansion["keyProperty"]
            if not values:
                unsupported_templates.append({"method": method, "path": template, "reason": "The source collection has no records to materialize."})
                continue
            for value in values:
                key = value.get(key_property)
                if key is None or not str(key).strip():
                    continue
                concrete_path = template.replace("{" + parameter + "}", str(key))
                output_file = route_file_path(concrete_path)
                target = safe_target(output, output_file)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                expanded_routes.append({"method": method, "template": template, "path": concrete_path, "file": output_file, "key": str(key)})
            continue

        unsupported_templates.append({"method": method, "path": template, "reason": "A static file cannot match an arbitrary path parameter. Add a checked-in concrete expansion or change the shared contract."})

    result = {
        "schemaVersion": 1,
        "fixtureSet": catalog["fixtureSet"],
        "dataClassification": catalog["dataClassification"],
        "apiRoutes": api_routes,
        "expandedRoutes": expanded_routes,
        "unsupportedTemplates": unsupported_templates,
        "unsupportedMethods": unsupported_methods,
        "limitations": [
            "Query strings are ignored because Pages returns fixed response files.",
            "POST is unavailable on GitHub Pages.",
            "Cross-origin browser requests need the UI and fixture host on the same origin or an external CORS-enabled proxy.",
        ],
    }
    (output / "github-pages-route-manifest.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Materialized {len(api_routes)} fixed GET routes and {len(expanded_routes)} concrete detail routes at {output}")
    print(f"Unsupported templates: {len(unsupported_templates)}; unsupported methods: {len(unsupported_methods)}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    materialize(args.output.resolve())


if __name__ == "__main__":
    main()
