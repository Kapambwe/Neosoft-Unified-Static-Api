from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROUTES_FILE = ROOT / "routes.json"
SITE = ROOT / "site"


def load_routes() -> dict:
    return json.loads(ROUTES_FILE.read_text(encoding="utf-8-sig"))


def build() -> None:
    catalog = load_routes()
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    (SITE / ".nojekyll").write_text("", encoding="utf-8")

    entries = []
    seen = set()
    for route in catalog["routes"]:
        method = route["method"].upper()
        path = route["path"]
        if method not in {"GET", "POST"} or (method == "POST" and route.get("readOnly") is not True):
            raise ValueError(f"Only GET and explicitly read-only POST routes can publish fixtures: {method} {path}")
        route_key = f"{method} {path}"
        if route_key in seen:
            raise ValueError(f"Duplicate route: {path}")
        seen.add(route_key)
        if not path.startswith("/api/") or ".." in Path(path).parts:
            raise ValueError(f"Unsafe or non-gateway route path: {path}")

        source = (ROOT / "fixtures" / route["fixture"]).resolve()
        if not source.is_relative_to((ROOT / "fixtures").resolve()) or not source.is_file():
            raise ValueError(f"Fixture missing or outside fixtures folder: {route['fixture']}")
        payload = json.loads(source.read_text(encoding="utf-8-sig"))
        versioned_fixture = f"{catalog['fixtureSet']}/{route['fixture']}"
        destination = (SITE / "fixtures" / versioned_fixture).resolve()
        if not destination.is_relative_to(SITE.resolve()):
            raise ValueError(f"Unsafe output path: {path}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        entries.append({
            "method": method,
            "path": path,
            "readOnly": route.get("readOnly", False),
            "fixture": versioned_fixture,
            "contentType": route.get("contentType", "application/json"),
            "queryPolicy": route.get("queryPolicy", "ignored"),
            "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "bytes": source.stat().st_size,
            "topLevelType": type(payload).__name__
        })
        if route.get("staticExpansion"):
            entries[-1]["staticExpansion"] = route["staticExpansion"]

    (SITE / "route-catalog.json").write_text(json.dumps({
        "schemaVersion": 1,
        "fixtureSet": catalog["fixtureSet"],
        "dataClassification": catalog["dataClassification"],
        "generatedAt": catalog["generatedAt"],
        "limitations": catalog["limitations"],
        "routes": entries
    }, indent=2) + "\n", encoding="utf-8")
    (SITE / "index.html").write_text(
        "<!doctype html>\n"
        "<html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Neosoft Unified Static API</title></head><body>"
        "<main><h1>Neosoft Unified Static API</h1>"
        "<p>Static JSON fixtures for UI testing only. This site is not a production API and contains no authoritative data.</p>"
        "<p>Supported route catalog: <a href=\"/route-catalog.json\">route-catalog.json</a>.</p>"
        f"<p>Fixture set: {catalog['fixtureSet']}. Configured API routes: {len(entries)}.</p>"
        "</main></body></html>\n", encoding="utf-8")
    (SITE / "_headers").write_text(
        "/fixtures/*\n"
        "  Cache-Control: public, max-age=31536000, immutable\n"
        "/route-catalog.json\n"
        "  Cache-Control: public, max-age=60\n", encoding="utf-8")
    (SITE / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    print(f"Built {len(entries)} static API routes at {SITE}")


def validate() -> None:
    catalog = load_routes()
    seen = set()
    for route in catalog["routes"]:
        method = route["method"].upper()
        if method not in {"GET", "POST"} or (method == "POST" and route.get("readOnly") is not True):
            raise ValueError(f"Write route is not supported: {route['method']} {route['path']}")
        route_key = f"{method} {route['path']}"
        if route_key in seen:
            raise ValueError(f"Duplicate route: {route['path']}")
        seen.add(route_key)
        source = ROOT / "fixtures" / route["fixture"]
        json.loads(source.read_text(encoding="utf-8-sig"))
    print(f"Validated {len(seen)} routes and fixture JSON files")


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "build"
    if action == "build":
        build()
    elif action == "validate":
        validate()
    else:
        raise SystemExit("Usage: python tools/build_site.py [build|validate]")
