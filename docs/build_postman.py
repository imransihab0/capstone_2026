"""Generate the Postman collection from the live OpenAPI schema.

    npm run backend          # in another terminal
    python3 docs/build_postman.py

Generated rather than hand-written so the collection cannot drift from the API
it documents. A stale collection at a defense is worse than none at all: it
invites an examiner to call an endpoint that no longer exists.
"""

from __future__ import annotations

import json
import pathlib
import sys
import urllib.error
import urllib.request

API = "http://127.0.0.1:8000/openapi.json"
OUT = pathlib.Path(__file__).parent / "Agrisense_API.postman_collection.json"

#: A realistic body for each endpoint that takes one, so the collection is
#: runnable rather than a list of empty shells.
EXAMPLES = {
    "/api/chat": {
        "session_id": "defense-demo",
        "message": "I have 2 bigha in Bogura, boro rice this rabi season, budget 30000 taka.",
        "image_data_url": None,
    },
    "/api/model": {"model": "deterministic-graph"},
}
SESSION = "defense-demo"


def main() -> int:
    try:
        with urllib.request.urlopen(API, timeout=10) as response:
            spec = json.loads(response.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Could not reach {API}: {exc}\nStart the backend with: npm run backend",
              file=sys.stderr)
        return 1

    folders: dict[str, list] = {}
    for path, methods in sorted(spec.get("paths", {}).items()):
        for method, operation in methods.items():
            if method not in ("get", "post", "patch", "delete"):
                continue
            tag = (operation.get("tags") or ["API"])[0]
            url_path = path.replace("{session_id}", SESSION)
            segments = [s for s in url_path.strip("/").split("/") if s]

            request = {
                "method": method.upper(),
                "header": [],
                "url": {
                    "raw": "{{baseUrl}}" + url_path,
                    "host": ["{{baseUrl}}"],
                    "path": segments,
                },
                "description": (
                    operation.get("description") or operation.get("summary") or ""
                ).strip(),
            }
            if path in EXAMPLES and method == "post":
                request["header"].append(
                    {"key": "Content-Type", "value": "application/json"}
                )
                request["body"] = {
                    "mode": "raw",
                    "raw": json.dumps(EXAMPLES[path], indent=2, ensure_ascii=False),
                    "options": {"raw": {"language": "json"}},
                }
            folders.setdefault(tag, []).append(
                {"name": f"{method.upper()} {path}", "request": request}
            )

    collection = {
        "info": {
            "name": "Agrisense API — SE-331 Capstone, DIU Group 17",
            "description": (
                "Generated from the live OpenAPI schema by docs/build_postman.py, so it "
                "cannot drift from the API it documents.\n\n"
                "Set {{baseUrl}} to http://127.0.0.1:8000.\n\n"
                "Note: POST /api/chat streams application/x-ndjson — one JSON object per "
                "line. Postman shows the whole stream once the turn completes; the "
                "per-event timing is visible in the browser client's trace panel."
            ),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "variable": [{"key": "baseUrl", "value": "http://127.0.0.1:8000"}],
        "item": [{"name": tag, "item": items} for tag, items in sorted(folders.items())],
    }

    OUT.write_text(json.dumps(collection, indent=2, ensure_ascii=False) + "\n")
    total = sum(len(items) for items in folders.values())
    print(f"Wrote {OUT.name} — {total} requests in {len(folders)} folders: "
          f"{', '.join(sorted(folders))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
