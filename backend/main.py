from contextlib import asynccontextmanager

from fastapi import FastAPI
from routers import auth, dataset, qa_pair, training_run, generation, chat, fine_tuned_model, status, bridge, library, search
from static_serve import mount_spa
from core import bind_guard
from core import docs_theme
from core import security_headers
from core import metrics


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # S15 (#17): LOCAL_MODE=true on a non-loopback bind refuses startup.
    bind_guard.ensure_local_mode_bind_ok()
    yield


# S16 (#18): version is surfaced here (FastAPI/openapi.json -> /docs) and in
# the CLI (`llmtuner --version`); keep in lockstep with the v0.2.0-rc git tag
# (S74 month close).
# S100: stock docs pages replaced by the branded routes in core/docs_theme
# (Swagger UI dark base + /docs.css overlay, themed ReDoc). docs_url/redoc_url
# must be None so FastAPI's own routes are not registered ahead of ours —
# Starlette matches the FIRST registered route for a path.
app = FastAPI(
    title="LLM Fine Tuner & Agent Tester API",
    version="0.2.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)

bind_guard.register(app)

# S44: CSP + baseline security headers on every http response. Added after
# bind_guard so it is the OUTER layer and also decorates the guard's 403s.
security_headers.register(app)

# S69: request-latency log lines + in-memory p50/p95 window feeding
# /api/status. Registered after security_headers so it is the OUTERMOST
# layer and times the full stack (guard 403s included).
metrics.register(app)

app.include_router(auth.router)
app.include_router(status.router)
app.include_router(dataset.router)
app.include_router(qa_pair.router)
app.include_router(training_run.router)
app.include_router(generation.router)
app.include_router(generation.status_router)
app.include_router(chat.router)
app.include_router(chat.picker_router)
app.include_router(fine_tuned_model.router)
app.include_router(library.router)
app.include_router(bridge.router)
app.include_router(bridge.ws_router)
# S74 (fixing the S73 drift catch): the S67 search router was imported but
# never mounted — /api/search 404'd on the live app while the tests passed
# because the test fixtures mount the router themselves. This line is pinned
# by tests/test_month_close_s74.py against the REAL app object.
app.include_router(search.router)

# S100: branded /docs + /redoc + /docs.css (ROADMAP "Brand and design":
# "Style the Swagger UI to match the app theme"). Registered here, before the
# SPA catch-all, so the exact paths win over the deep-link fallback.
docs_theme.register(app)


@app.get("/health")
def health_check():
    return {"status": "ok"}


# Registered last: the SPA catch-all only sees what the routes above do not.
mount_spa(app)