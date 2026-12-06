"""S100: brand the API docs — Swagger UI + ReDoc themed to match the app.

Closes the ROADMAP "Brand and design" box "Style the Swagger UI to match the
app theme". FastAPI's stock /docs is the loud swagger-green default and /redoc
is pure white — neither reads as LLM Tuner. This module replaces both pages
with routes that render the SAME CDN bundles (S44's CSP exemption for /docs
and /redoc still applies, nothing about the header policy changes) but with:

- Swagger UI: the official dark CSS variant (same swagger-ui-dist@5 pin) as
  the base, plus a same-origin ``/docs.css`` overlay carrying the app palette
  (the exact dark tokens from frontend/src/theme.css).
- ReDoc: the theme attribute on the <redoc> element (primary/violet brand,
  dark background, app font stack).
- ``persistAuthorization`` so the Authorize dialog survives a page reload —
  the docs page IS the agent-tester's dev console; losing the JWT on refresh
  was the daily papercut.

No new dependencies, no static files: the CSS rides as an in-memory route so
it ships with the backend on :8090 (dist/ is the frontend build; docs.css is
API furniture). The SPA catch-all must stay registered AFTER these routes so
the exact /docs, /redoc and /docs.css paths win (mount_spa is last in main.py).
"""

import json

from fastapi import FastAPI
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, Response

# Same CDN pins FastAPI 0.141 ships by default — only the swagger-ui.css file
# swaps to the dark variant, so the CSP-exempt story is byte-for-byte the same
# hosts as before (cdn.jsdelivr.net), no new origins.
SWAGGER_JS_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"
SWAGGER_CSS_DARK_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-dark.css"
REDOC_JS_URL = "https://cdn.jsdelivr.net/npm/redoc@2/bundles/redoc.standalone.js"

FAVICON_URL = "/favicon.svg"  # served from frontend/dist by mount_spa

# Dark tokens lifted verbatim from frontend/src/theme.css (S4-era design
# system) so the docs read as the same product. Keep in sync by eye; the
# overlay below is the only place they are duplicated.
THEME_CSS = """/* S100: LLM Tuner overlay for the Swagger UI dark base.
   Palette = frontend/src/theme.css dark tokens (--bg/--surface/--primary). */
.swagger-ui { color: #E8E8F0; font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }
.swagger-ui .topbar { background: #14161A; border-bottom: 1px solid #2A2A38; }
.swagger-ui .topbar .download-url-wrapper .download-url-button,
.swagger-ui .authorize-wrapper .btn,
.swagger-ui .auth-btn-wrapper .btn.authorize { background: #6359DD; }
.swagger-ui .opblock-tag, .swagger-ui .info .title, .swagger-ui h4 { color: #F2F2F7; }
.swagger-ui .info .title small { background: #7C74F2; }
.swagger-ui .opblock { border-color: #2A2A38; background: #14161A; box-shadow: none; }
.swagger-ui .opblock .opblock-summary { border-color: rgba(124, 116, 242, 0.35); }
.swagger-ui .opblock.opblock-get .opblock-summary-method { background: #7C74F2; }
.swagger-ui .opblock__content, .swagger-ui .highlight-code, .swagger-ui .microlight,
.swagger-ui .responses-inner .microlight { background: #1C1F25; }
.swagger-ui .response-col_status .response-undocumented,
.swagger-ui table.model td, .swagger-ui section.models { color: #9A9AB0; }
.swagger-ui section.models { border-color: #2A2A38; }
.swagger-ui a, .swagger-ui .model-hint, .swagger-ui .prop-format { color: #2DD4BF; }
"""

# Swagger UI knobs: list = every endpoint readable one-line-deep; filter adds
# the top search box (the ⌘K culture applied to the schema); persist keeps the
# authorized JWT across reloads; duration stamps every "try it" round trip.
SWAGGER_UI_PARAMETERS = {
    "docExpansion": "list",
    "filter": True,
    "persistAuthorization": True,
    "displayRequestDuration": True,
    "withCredentials": False,
}

REDOC_THEME = {
    "colors": {
        "primary": {"main": "#7C74F2", "contrastText": "#FFFFFF"},
        "http": {
            "get": "#7C74F2",
            "post": "#4ADE80",
            "put": "#FBBF24",
            "patch": "#2DD4BF",
            "delete": "#F87171",
        },
        "success": {"main": "#4ADE80"},
        "text": {"primary": "#E8E8F0", "secondary": "#9A9AB0"},
        "background": {"default": "#0B0C0E", "dark": "#14161A", "light": "#1C1F25"},
    },
    "schemaColors": {"type": "#2DD4BF"},
    "typography": {
        "fontSize": "14px",
        "lineHeight": "1.5",
        "fontFamily": 'ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif',
        "headings": {"fontFamily": "inherit", "fontWeight": "600"},
        "code": {"fontFamily": 'ui-monospace, SFMono-Regular, Menlo, monospace'},
    },
    "hideDownloadButton": True,
    "menu": {"background": {"dark": "#14161A"}},
}


def swagger_ui_html(_request) -> HTMLResponse:
    """The branded Swagger UI page: dark base CSS + app overlay on /docs.css."""
    page = get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="LLM Tuner — API docs",
        swagger_js_url=SWAGGER_JS_URL,
        swagger_css_url=SWAGGER_CSS_DARK_URL,
        swagger_favicon_url=FAVICON_URL,
        swagger_ui_parameters=SWAGGER_UI_PARAMETERS,
    )
    html = page.body.decode("utf-8")
    # Inject the same-origin overlay right after the CDN stylesheet.
    html = html.replace(
        SWAGGER_CSS_DARK_URL + '"',
        SWAGGER_CSS_DARK_URL + '"><link rel="stylesheet" href="/docs.css"',
        1,
    )
    return HTMLResponse(html)


def redoc_html(_request) -> HTMLResponse:
    """The branded ReDoc page: the theme rides Redoc.init's options object."""
    theme_js = json.dumps(REDOC_THEME, separators=(",", ":")).replace("</", "<\\/")
    return HTMLResponse(
        f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>LLM Tuner — API reference (ReDoc)</title>
<link rel="icon" type="image/svg+xml" href="{FAVICON_URL}"/>
<script src="{REDOC_JS_URL}" defer></script>
<style>body{{margin:0;background:#0B0C0E}}</style>
</head>
<body>
<redoc id="redoc"></redoc>
<script>
  function initRedoc() {{ Redoc.init('/openapi.json', {theme_js}, document.getElementById('redoc')); }}
  if (window.Redoc) {{ initRedoc(); }} else {{ window.addEventListener('load', initRedoc); }}
</script>
</body>
</html>"""
    )


def theme_css(_request) -> Response:
    return Response(content=THEME_CSS, media_type="text/css")


def register(app: FastAPI) -> None:
    """Mount the branded docs routes. main.py must construct FastAPI with
    docs_url=None/redoc_url=None (the stock routes would collide) and call
    this BEFORE mount_spa so the SPA catch-all does not shadow them."""
    app.add_route(
        "/docs", swagger_ui_html, methods=["GET"], include_in_schema=False
    )
    app.add_route("/redoc", redoc_html, methods=["GET"], include_in_schema=False)
    app.add_route("/docs.css", theme_css, methods=["GET"], include_in_schema=False)
