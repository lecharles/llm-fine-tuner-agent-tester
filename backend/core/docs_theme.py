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

from fastapi import FastAPI, Request
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse, Response

# Same CDN pins FastAPI 0.141 ships by default — only the swagger-ui.css file
# swaps to the dark variant, so the CSP-exempt story is byte-for-byte the same
# hosts as before (cdn.jsdelivr.net), no new origins.
SWAGGER_JS_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"
SWAGGER_CSS_DARK_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-dark.css"
SWAGGER_CSS_LIGHT_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css"
REDOC_JS_URL = "https://cdn.jsdelivr.net/npm/redoc@2/bundles/redoc.standalone.js"

FAVICON_URL = "/favicon.svg"  # served from frontend/dist by mount_spa

# S101 (theme coherence): the docs pages now FOLLOW the app's resolved theme.
# frontend/src/theme.ts mirrors the resolved "light"/"dark" into this cookie on
# every applyTheme(); a ?theme= query param overrides it (shareable/permalink
# half, and the test seam). Both sources are validated against a two-value
# whitelist BEFORE touching any rendered byte, so hostile values fall back to
# dark and can never ride into HTML/CSS.
THEME_COOKIE = "llmtuner_theme"
VALID_THEMES = ("light", "dark")


def _theme_of(request: Request) -> str:
    query = request.query_params.get("theme")
    if query in VALID_THEMES:
        return query
    cookie = request.cookies.get(THEME_COOKIE)
    if cookie in VALID_THEMES:
        return cookie
    return "dark"  # honest default: pre-S101 sessions, curl, bots

# Dark tokens lifted verbatim from frontend/src/theme.css (S4-era design
# system) so the docs read as the same product. Keep in sync by eye; the
# overlays below are the only place they are duplicated.
THEME_CSS_DARK = """/* S100: LLM Tuner overlay for the Swagger UI dark base.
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

# S101: the light overlay. Same selectors, the [data-theme="light"] tokens from
# theme.css (--bg #F7F6F2, --surface #FFFFFF, --primary #5A50D6, --primary-strong
# #4C43BF, guide teal #0B7C72 deepened for AA on white). Elevation rides shadow
# in light mode, so opblocks are white on the off-white page, not a second fill.
THEME_CSS_LIGHT = """/* S101: LLM Tuner overlay for the Swagger UI light base.
   Palette = frontend/src/theme.css light tokens. */
.swagger-ui { color: #1A1B1E; font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }
.swagger-ui .topbar { background: #FFFFFF; border-bottom: 1px solid #E5E3DD; }
.swagger-ui .topbar .download-url-wrapper .download-url-button,
.swagger-ui .authorize-wrapper .btn,
.swagger-ui .auth-btn-wrapper .btn.authorize { background: #4C43BF; }
.swagger-ui .opblock-tag, .swagger-ui .info .title, .swagger-ui h4 { color: #1A1B1E; }
.swagger-ui .info .title small { background: #5A50D6; }
.swagger-ui .opblock { border-color: #E5E3DD; background: #FFFFFF; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06); }
.swagger-ui .opblock .opblock-summary { border-color: rgba(90, 80, 214, 0.35); }
.swagger-ui .opblock.opblock-get .opblock-summary-method { background: #5A50D6; }
.swagger-ui .opblock__content, .swagger-ui .highlight-code, .swagger-ui .microlight,
.swagger-ui .responses-inner .microlight { background: #F7F6F2; }
.swagger-ui .response-col_status .response-undocumented,
.swagger-ui table.model td, .swagger-ui section.models { color: #6A6E76; }
.swagger-ui section.models { border-color: #E5E3DD; }
.swagger-ui a, .swagger-ui .model-hint, .swagger-ui .prop-format { color: #0B7C72; }
"""


def _docs_css(theme: str) -> str:
    return THEME_CSS_LIGHT if theme == "light" else THEME_CSS_DARK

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

REDOC_THEME_DARK = {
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

# S101: the light sibling — the SAME hues deepened exactly as theme.css does in
# [data-theme="light"] (#7C74F2→#5A50D6, teal #2DD4BF→#0B7C72, --bg #F7F6F2) so
# ReDoc reads as the app on a white OS, not as a dark island.
REDOC_THEME_LIGHT = {
    "colors": {
        "primary": {"main": "#5A50D6", "contrastText": "#FFFFFF"},
        "http": {
            "get": "#5A50D6",
            "post": "#147A3C",
            "put": "#8A5E0B",
            "patch": "#0B7C72",
            "delete": "#C22B36",
        },
        "success": {"main": "#147A3C"},
        "text": {"primary": "#1A1B1E", "secondary": "#6A6E76"},
        "background": {"default": "#F7F6F2", "dark": "#FFFFFF", "light": "#FFFFFF"},
    },
    "schemaColors": {"type": "#0B7C72"},
    "typography": REDOC_THEME_DARK["typography"],
    "hideDownloadButton": True,
    "menu": {"background": {"dark": "#FFFFFF"}},
}


def _redoc_theme(theme: str) -> dict:
    return REDOC_THEME_LIGHT if theme == "light" else REDOC_THEME_DARK


def swagger_ui_html(request: Request) -> HTMLResponse:
    """Branded Swagger UI: theme-appropriate base CSS + the app overlay."""
    theme = _theme_of(request)
    base_css = SWAGGER_CSS_LIGHT_URL if theme == "light" else SWAGGER_CSS_DARK_URL
    page = get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="LLM Tuner — API docs",
        swagger_js_url=SWAGGER_JS_URL,
        swagger_css_url=base_css,
        swagger_favicon_url=FAVICON_URL,
        swagger_ui_parameters=SWAGGER_UI_PARAMETERS,
    )
    html = page.body.decode("utf-8")
    # Inject the same-origin overlay right after the CDN stylesheet. A plain
    # link already agrees with the page when the theme came from the cookie
    # (the /docs.css request carries the same cookie); a ?theme= override must
    # RIDE the link, or the overlay would resolve from the cookie and mismatch
    # the page (the ?theme=dark-with-a-light-cookie case).
    override = request.query_params.get("theme") in VALID_THEMES
    css_href = f"/docs.css?theme={theme}" if override else "/docs.css"
    html = html.replace(
        base_css + '"',
        base_css + f'"><link rel="stylesheet" href="{css_href}"',
        1,
    )
    return HTMLResponse(html)


def redoc_html(request: Request) -> HTMLResponse:
    """The branded ReDoc page: the theme rides Redoc.init's options object."""
    theme = _theme_of(request)
    body_bg = "#F7F6F2" if theme == "light" else "#0B0C0E"
    theme_js = json.dumps(_redoc_theme(theme), separators=(",", ":")).replace("</", "<\\/")
    return HTMLResponse(
        f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>LLM Tuner — API reference (ReDoc)</title>
<link rel="icon" type="image/svg+xml" href="{FAVICON_URL}"/>
<script src="{REDOC_JS_URL}" defer></script>
<style>body{{margin:0;background:{body_bg}}}</style>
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


def theme_css(request: Request) -> Response:
    return Response(content=_docs_css(_theme_of(request)), media_type="text/css")


def register(app: FastAPI) -> None:
    """Mount the branded docs routes. main.py must construct FastAPI with
    docs_url=None/redoc_url=None (the stock routes would collide) and call
    this BEFORE mount_spa so the SPA catch-all does not shadow them."""
    app.add_route(
        "/docs", swagger_ui_html, methods=["GET"], include_in_schema=False
    )
    app.add_route("/redoc", redoc_html, methods=["GET"], include_in_schema=False)
    app.add_route("/docs.css", theme_css, methods=["GET"], include_in_schema=False)
