"""S101 — theme coherence: the branded docs FOLLOW the app theme.

frontend/src/theme.ts mirrors the resolved "light"/"dark" into the
llmtuner_theme cookie; core/docs_theme.py reads it (a ?theme= query param
overrides — the shareable one-shot) and serves the matching Swagger/ReDoc
palette. Every assertion rides the REAL main.app (December rule 5 — the
S74 mount-bug lesson: fixture-mounted tests hide integration lies).
"""

import main
from fastapi.testclient import TestClient

DARK_PRIMARY = "#7C74F2"    # theme.css :root --primary
LIGHT_PRIMARY = "#5A50D6"   # theme.css [data-theme="light"] --primary
DARK_BG = "#0B0C0E"
LIGHT_BG = "#F7F6F2"
COOKIE = "llmtuner_theme"


def client(**cookies) -> TestClient:
    c = TestClient(main.app)
    for k, v in cookies.items():
        c.cookies.set(k, v)
    return c


def test_no_signal_stays_dark_the_honest_default():
    # Fresh curl / pre-S101 session / bots: nothing rides in, dark rides out
    # — the S100 behavior, re-pinned so this slice is additive, not a swap.
    r = client().get("/docs")
    assert r.status_code == 200
    assert "swagger-ui-dist@5/swagger-ui-dark.css" in r.text
    assert 'href="/docs.css"' in r.text  # plain link, no query noise
    # the light base is NOT secretly linked too (substring-safe: the dark
    # file is swagger-ui-dark.css, so the bare name only matches the light one)
    assert "swagger-ui-dist@5/swagger-ui.css" not in r.text


def test_light_cookie_flips_swagger_to_the_light_base():
    r = client(**{COOKIE: "light"}).get("/docs")
    assert r.status_code == 200
    # light base CSS from the SAME pinned swagger-ui-dist@5 CDN origin
    assert "swagger-ui-dist@5/swagger-ui.css" in r.text
    assert "swagger-ui-dark.css" not in r.text
    # the cookie already agrees with /docs.css, so the link stays plain
    assert 'href="/docs.css"' in r.text


def test_light_cookie_serves_light_overlay_and_redoc():
    css = client(**{COOKIE: "light"}).get("/docs.css")
    assert css.status_code == 200
    assert css.headers["content-type"].startswith("text/css")
    assert LIGHT_PRIMARY in css.text        # deepened violet for AA on white
    assert "#0B7C72" in css.text            # light guide teal
    assert DARK_PRIMARY not in css.text     # not dark tokens wearing light clothes
    redoc = client(**{COOKIE: "light"}).get("/redoc")
    assert redoc.status_code == 200
    assert LIGHT_PRIMARY in redoc.text      # theme.colors.primary.main
    assert LIGHT_BG in redoc.text           # --bg + body background
    assert DARK_BG not in redoc.text


def test_query_param_overrides_the_cookie_both_directions():
    c = client(**{COOKIE: "light"})
    r = c.get("/docs?theme=dark")           # share a dark permalink from a
    assert "swagger-ui-dark.css" in r.text  # light session — page wins
    assert "swagger-ui-dist@5/swagger-ui.css" not in r.text
    # ...and the overlay link MUST carry the override, or the follow-up
    # /docs.css request would resolve from the (light) cookie and mismatch.
    assert 'href="/docs.css?theme=dark"' in r.text
    css = c.get("/docs.css?theme=dark")     # the pinned follow-up half
    assert DARK_PRIMARY in css.text
    assert LIGHT_PRIMARY not in css.text
    # opposite direction: dark cookie, light override
    r2 = client(**{COOKIE: "dark"}).get("/redoc?theme=light")
    assert LIGHT_PRIMARY in r2.text and DARK_PRIMARY not in r2.text


def test_hostile_theme_values_cannot_ride_the_render():
    # Whitelist BEFORE render: soup falls back to dark and the payload never
    # appears in the bytes — these routes are public (CSP-exempt HTML), so
    # the two-value whitelist is the whole defense and gets pinned as such.
    evil = '</style><script>alert(1)</script>'
    for path in ("/docs", "/redoc", "/docs.css"):
        r = client().get(f"{path}?theme={evil}")
        assert r.status_code == 200
        assert "alert(1)" not in r.text
        assert "swagger-ui" in r.text or "redoc" in r.text or ".swagger-ui" in r.text
    r = client(**{COOKIE: evil}).get("/docs")
    assert "alert(1)" not in r.text
    assert "swagger-ui-dark.css" in r.text  # fell back to the honest default
    # partial-looking soup must not smuggle "light" through a prefix match
    assert client(**{COOKIE: "lightish"}).get("/docs.css").text.count(LIGHT_PRIMARY) == 0


def test_cookie_light_keeps_the_s44_header_baseline():
    # The theme fork must not disturb the security surface: /docs and /redoc
    # stay CSP-exempt (CDN bundles), everything else keeps the S44 set —
    # in BOTH themes.
    for cookies in ({}, {COOKIE: "light"}):
        c = client(**cookies)
        for path in ("/docs", "/redoc"):
            r = c.get(path)
            assert r.status_code == 200
            assert "content-security-policy" not in r.headers
            assert r.headers["x-content-type-options"] == "nosniff"
            assert r.headers["x-frame-options"] == "DENY"
        css = c.get("/docs.css")
        assert "content-security-policy" in css.headers  # same-origin furniture
        assert css.headers["x-content-type-options"] == "nosniff"
