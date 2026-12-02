"""Training error explainer phase 2 (S96): LLM escalation of rule-miss failures.

The S29 explainer (training/explainer.py) is a deterministic rule map — fast,
free, offline, and honest about what it does NOT know: when nothing matches it
returns one "Unclassified failure" entry whose fix literally says "copy the
error to issue #33 and the lane will teach the explainer this case". The
ROADMAP's "Training error explainer" section names the missing half: feed the
backend log to an LLM and get a plain-language explanation for failures the
rules have never seen. This module ships that half, ON TOP of the rules (never
instead of them — a matched rule is more trustworthy than a confident model).

Contract, deliberately narrow:
- callers (routers/training_run.py) invoke this ONLY from an explicit user
  action ("Explain with AI"); no automatic GET ever spends a hosted call;
- the failure log is REDACTED (API-key-shaped tokens) and CLIPPED to its tail
  before it may leave the process — a traceback can quote an env var or a
  request line that carried a credential, and we refuse to forward that to a
  third party (or to Ollama on another host);
- any provider failure degrades to a structured result with llm_used=False +
  an actionable error string — the endpoint never 500s because a model said no;
- one successful answer per (run, error text) is cached in memory: the raw
  error is immutable for a finished run, so re-clicking must not re-bill.
  Restart clears the cache, same life as S69's metrics window.

The provider walk itself is entirely api_agents' (Anthropic -> OpenAI ->
local Ollama ladder, S26/S37/S41); importing api_agents from backend code is
the sanctioned direction of the ADR-002 boundary, and nothing here touches
models/schemas/database.
"""

from __future__ import annotations

import hashlib
import re
import threading

from api_agents import call_json_tool

TOOL_NAME = "emit_error_explanation"

# Bounds on what the hosted model gets back and what we render: a run card is
# not an essay. FIELD/MAX_ENTRIES caps also immunize the UI against a model
# that rambles; LOG caps bound token cost on a 200 KB traceback.
MAX_ENTRIES = 4
FIELD_LIMIT = 500
LOG_LIMIT = 6000
CLIP_MARKER = "[... earlier log truncated ...]"

EXPLAIN_SCHEMA = {
    "type": "object",
    "properties": {
        "entries": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "cause": {"type": "string"},
                    "fix": {"type": "string"},
                },
                "required": ["title", "cause", "fix"],
            },
        }
    },
    "required": ["entries"],
}

SYSTEM_PROMPT = (
    "You explain failed language-model fine-tuning runs to a non-engineer. "
    "The run happened on Apple Silicon using mlx-lm (QLoRA by default, "
    "mlx_lm.fuse for export), sometimes with Ollama models alongside. "
    "You are given the recorded error text of ONE failed run. Say what most "
    "likely went wrong and give concrete, ordered fixes that apply to that "
    "setup. Be plain and specific; never invent file paths or settings the "
    "error does not mention. Return your reading only through the "
    "emit_error_explanation tool, 1 to 4 entries."
)

# Secret-shaped tokens that crash output can echo (env dumps in exception
# reprs, "Authorization: Bearer ..." in httpx error lines, HF/gh tokens in
# download errors). Over-redaction is the accepted failure mode: a lost hex
# string never hurts an explanation; a leaked key does. Each pattern's
# replacement preserves a tiny head so the user can still tell WHICH cred
# was in the log ("sk-ant-[REDACTED…]").
_SECRET_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"), "sk-ant-[REDACTED]"),
    (re.compile(r"sk-[A-Za-z0-9_\-]{12,}"), "sk-[REDACTED]"),
    (re.compile(r"hf_[A-Za-z0-9]{12,}"), "hf_[REDACTED]"),
    (re.compile(r"ghp_[A-Za-z0-9]{12,}"), "ghp_[REDACTED]"),
    (
        # No \b guard on purpose: "OPENAI_API_KEY=" must match too, and the
        # [:=] that follows the keyword keeps prose like "token count 3" safe.
        re.compile(r"(?i)(authorization|api[_ -]?key|access[_ -]?token|token|secret|password)(\s*[:=]\s*)(\S+)"),
        r"\1\2[REDACTED]",
    ),
]


def redact_secrets(text: str) -> str:
    """Blank out credential-shaped substrings before the log may leave the box."""
    for pattern, replacement in _SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def build_user_prompt(error_text: str) -> str:
    """The user turn: redacted + tail-clipped error blob and the ask.

    The TAIL is what we keep — tracebacks end at the actual exception, and the
    mlx runner already persists its own tail-shaped error_message (#42).
    """
    safe = redact_secrets(error_text).strip()
    if len(safe) > LOG_LIMIT:
        safe = CLIP_MARKER + "\n" + safe[-LOG_LIMIT:]
    return (
        "A fine-tuning run failed. Recorded error text (possibly truncated "
        "to its tail, secrets redacted):\n\n"
        f"{safe}\n\n"
        "Explain what went wrong and how to fix it, as 1-4 tool entries: "
        "title (short, plain words), cause (1-2 sentences), fix (concrete "
        "steps for this mlx-lm / Ollama setup)."
    )


def _string(entry: dict, key: str) -> str:
    raw = entry.get(key)
    if raw is None or isinstance(raw, (dict, list)):
        return ""
    # Numbers/bools survive as text; a model returning title=42 is wrong, not
    # fatal. Everything is flattened to a single line of bounded length.
    return " ".join(str(raw).split())[:FIELD_LIMIT]


def sanitize_entries(result: object) -> list[dict]:
    """Coerce a model reply into [{title, cause, fix}] strings.

    call_json_tool forces the schema but does not validate the reply's
    contents against it (a small local model can return anything). Junk
    entries are dropped, not 500'd; we never render raw model objects.
    """
    if not isinstance(result, dict):
        return []
    raw = result.get("entries")
    if not isinstance(raw, list):
        return []
    entries: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        title = _string(item, "title")
        cause = _string(item, "cause")
        fix = _string(item, "fix")
        if not (title or cause or fix):
            continue
        entries.append({"title": title, "cause": cause, "fix": fix})
        if len(entries) >= MAX_ENTRIES:
            break
    return entries


_CACHE_LIMIT = 64
_cache: dict[str, list[dict]] = {}  # insertion-ordered; fine for a bounded dict
_cache_lock = threading.Lock()


def _cache_key(run_id: int, error_text: str) -> str:
    digest = hashlib.sha256(error_text.encode("utf-8", "replace")).hexdigest()[:16]
    return f"{run_id}:{digest}"


def reset_cache() -> None:
    """Test seam (same spirit as S15/S60 limiter resets): the cache is
    process-local and restart-clears in production."""
    with _cache_lock:
        _cache.clear()


def _friendly_failure(exc: Exception) -> str:
    """One bounded, actionable line instead of a provider stack trace."""
    text = " ".join(str(exc).split())[:300]
    return (
        f"The explanation model could not answer: {text}. "
        "Check the provider keys (or a reachable Ollama) on the backend host, "
        "then try again — the rule-based readings above still apply."
    )


def explain_with_llm(run_id: int, error_text: str) -> dict:
    """One LLM reading for this failure, best effort.

    Returns {entries, llm_used, cached, error}. Never raises: every provider
    or parse failure comes back as llm_used=False with a human error string,
    so the caller can always render the deterministic rules underneath.
    """
    key = _cache_key(run_id, error_text)
    with _cache_lock:
        hit = _cache.get(key)
    if hit is not None:
        return {"entries": list(hit), "llm_used": True, "cached": True, "error": None}
    try:
        result = call_json_tool(
            system=SYSTEM_PROMPT,
            user=build_user_prompt(error_text),
            tool_name=TOOL_NAME,
            input_schema=EXPLAIN_SCHEMA,
            max_tokens=1024,
        )
    except Exception as exc:  # provider ladder says no — degrade, never 500
        return {"entries": [], "llm_used": False, "cached": False, "error": _friendly_failure(exc)}
    entries = sanitize_entries(result)
    if not entries:
        return {
            "entries": [],
            "llm_used": False,
            "cached": False,
            "error": (
                "The model answered but nothing usable came back. Try again — "
                "the rule-based readings above still apply."
            ),
        }
    with _cache_lock:
        if len(_cache) >= _CACHE_LIMIT:  # FIFO eviction, tiny bounded store
            _cache.pop(next(iter(_cache)))
        _cache[key] = entries
    return {"entries": entries, "llm_used": True, "cached": False, "error": None}
