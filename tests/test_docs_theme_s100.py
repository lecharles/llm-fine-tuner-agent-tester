"""S100 — branded API docs (Swagger UI + ReDoc themed to the app).

Rule 5 (December lane rules): every assertion rides the REAL main.app, not a
fixture-mounted stand-in — the docs routes live on the app object itself.
"""

import main
from fastapi.testclient import TestClient

BRAND_VIOLET = "#7C74F2"  # theme.css --primary (dark tokens)


def client():
    return TestClient(main.app)


def test_docs_serves_branded_swagger_on_real_app():
    r = client().get("/docs")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    html = r.text
    # dark base CSS from the same pinned swagger-ui-dist@5 CDN (no new origins)
    assert "swagger-ui-dist@5/swagger-ui-dark.css" in html
    assert "swagger-ui-dist@5/swagger-ui-bundle.js" in html
    # same-origin palette overlay injected right after the base stylesheet
    assert '<link rel="stylesheet" href="/docs.css">' in html
    # branded title + favicon from the built shell
    assert "LLM Tuner — API docs" in html
    assert "/favicon.svg" in html
    # UX knobs: list expansion, schema filter, JWT survives reload, timings
    assert '"docExpansion":"list"' in html or '"docExpansion": "list"' in html
    assert "persistAuthorization" in html
    assert "filter" in html


def test_docs_css_is_same_origin_pure_css_with_palette():
    r = client().get("/docs.css")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/css")
    assert BRAND_VIOLET in r.text          # the app primary rides through
    assert "topbar" in r.text              # the loud green bar is retinted
    # /docs.css is NOT CSP-exempt (it is same-origin furniture); the S44
    # baseline headers must decorate it anyway.
    assert "content-security-policy" in r.headers
    assert r.headers["x-content-type-options"] == "nosniff"


def test_redoc_is_themed_and_loads_the_schema():
    r = client().get("/redoc")
    assert r.status_code == 200
    html = r.text
    assert "redoc@2/bundles/redoc.standalone.js" in html
    assert "/openapi.json" in html
    assert BRAND_VIOLET in html            # theme.colors.primary.main
    assert "#0B0C0E" in html               # theme background = --bg
    assert "hideDownloadButton" in html    # no anonymous spec-download affordance


def test_csp_exemption_still_applies_to_the_custom_docs_pages():
    # S44/S60 shipped "/docs and /redoc are exempt from the CSP only" —
    # pinned on the REAL app now that our routes answer there instead of
    # FastAPI's stock ones. The other three baseline headers still ride.
    c = client()
    for path in ("/docs", "/redoc"):
        r = c.get(path)
        assert r.status_code == 200
        assert "content-security-policy" not in r.headers
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["referrer-policy"] == "no-referrer"
        assert r.headers["x-frame-options"] == "DENY"


def test_stock_docs_routes_are_off_and_the_schema_is_untouched():
    assert main.app.docs_url is None
    assert main.app.redoc_url is None
    # the custom routes stay out of the schema...
    paths = main.app.openapi()["paths"]
    assert "/docs" not in paths and "/redoc" not in paths and "/docs.css" not in paths
    # ...and /openapi.json itself is unchanged, version still in lockstep.
    r = client().get("/openapi.json")
    assert r.status_code == 200
    assert r.json()["info"]["version"] == main.app.version


def test_docs_paths_win_over_the_spa_catchall():
    # mount_spa deep-links /anything into index.html; the exact docs paths
    # must never fall through to the shell (this is the shadowing that
    # made Starlette order a first-match rule — pinned, S74 lesson).
    r = client().get("/docs")
    assert "swagger-ui-bundle.js" in r.text
    assert 'id="root"' not in r.text  # not the SPA index
