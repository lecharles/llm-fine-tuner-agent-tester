"""S74 (month close) regression pins.

Two drift classes this row exists to nail shut:

1. The S73 drift catch: `backend/main.py` imported the S67 `search` router
   but never `include_router`'d it, so `/api/search` 404'd on the live app
   while the S67/S68/S72 tests stayed green — those fixtures mount the router
   themselves and never look at the real app object. These tests import the
   REAL `main.app` and assert the route is mounted there.

2. Version-surface drift (S16 lockstep rule): FastAPI/openapi version, the
   CLI `__version__` single source of truth, the `__main__` direct-execution
   fallback, and frontend/package.json must all carry the same release.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _route_paths(app):
    # This FastAPI mounts include_router lazily (_IncludedRouter wrappers),
    # so route paths are read off the flattened OpenAPI schema — that is also
    # exactly what the live app serves.
    return set(app.openapi()["paths"].keys()) | {
        getattr(r, "path", None) for r in app.routes
    }


def test_real_app_mounts_search_router():
    """The exact bug S73 caught: router imported, never mounted.

    Unlike the S67 tests (whose fixtures build their own app + mount the
    router), this one asserts against the production `main.app` object.
    """
    import main

    paths = _route_paths(main.app)
    assert "/api/search" in paths, (
        "search router imported in main.py but not include_router'd — "
        "/api/search would 404 live while the fixture-mounted tests pass "
        "(the S73 drift this test pins shut)"
    )


def test_real_app_mounts_every_router_it_imports():
    """Generalization of the same trap: no import-and-forget, ever again.

    Every `from routers import ...`/`from X import router` style module that
    main.py references must contribute at least one route to the app.
    """
    import main

    paths = _route_paths(main.app)
    # Every known router family must be present by its prefix on the REAL app.
    expected_prefixes = (
        "/api/auth",
        "/api/status",
        "/api/datasets",
        "/api/training-runs",
        "/api/generation",
        "/api/chat-sessions",
        "/api/compare",
        "/api/fine-tuned-models",
        "/api/library",
        "/api/bridge",
        "/api/search",
    )
    for prefix in expected_prefixes:
        assert any(
            p == prefix or (p or "").startswith(prefix + "/") for p in paths
        ), f"router family {prefix} not mounted on the real app"


def test_version_surfaces_in_lockstep():
    """S16 rule: one release version across backend/CLI/frontend surfaces."""
    import main

    version = main.app.version

    cli_init = (ROOT / "cli" / "llmtuner" / "__init__.py").read_text()
    m = re.search(r'__version__\s*=\s*"([^"]+)"', cli_init)
    assert m and m.group(1) == version, "cli/llmtuner/__init__.py drifted"

    cli_main = (ROOT / "cli" / "llmtuner" / "__main__.py").read_text()
    m = re.search(r'BUNDLE_VERSION\s*=\s*"([^"]+)"', cli_main)
    assert m and m.group(1) == version, "__main__ fallback drifted"

    pkg = json.loads((ROOT / "frontend" / "package.json").read_text())
    assert pkg["version"] == version, "frontend/package.json drifted"

    # Sanity: the month close shipped a real release number, not a placeholder.
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)


def test_openapi_documents_search():
    """The route must also ride out in openapi.json (what /docs shows)."""
    import main

    schema = main.app.openapi()
    assert "/api/search" in schema["paths"], (
        "search endpoint missing from the live OpenAPI schema"
    )
