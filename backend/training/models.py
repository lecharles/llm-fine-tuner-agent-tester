"""S103 (ROADMAP "Additional small model families beyond Llama"): the
trainable base-model catalog — one source of truth for backend + web UI.

Every entry is a 4-bit MLX community repo (QLoRA-ready, per Phase 2's default)
plus its full-precision bf16 twin used for the fuse step (docs/RESEARCH_MLX.md:
fusing an adapter onto the quantized base hits dtype errors, so GGUF/export
runs against the bf16 twin). Repo ids AND their bf16 twins were existence-
smoked against the HuggingFace API (HTTP 200 per repo) on the lane VPS at
build time; nothing here is guessed.

Kept deliberately pure stdlib: the Mac app, the VPS, and the test suite all
import this without torch/mlx anywhere in sight (the S62 no-drift lesson —
backend and CLI read the same table).

Why these families:
- Llama 3.2 ........ the balanced default, smallest memory floor, ships-first.
- Qwen2.5 ......... strong multilingual (30+ languages) at the same sizes.
- Gemma 3 ......... Google's small line; tidy instruction style, 1B is tiny.
Phi-4-mini is intentionally NOT here: its mlx-community 4-bit repo exists but
no public bf16 twin could be verified, and the fuse step needs one — revisit
at a Mac-verify checkpoint if a twin shows up.
"""

DEFAULT_REPO = "mlx-community/Llama-3.2-1B-Instruct-4bit"

# Ordered smallest/quickest first; the UI renders this order verbatim.
CATALOG: list[dict] = [
    {
        "repo": "mlx-community/Llama-3.2-1B-Instruct-4bit",
        "label": "Llama 3.2 1B",
        "family": "Llama",
        "params": "1.0B",
        "approx_disk_mb": 700,
        "note": (
            "The balanced default — fastest to download and train, runs on any "
            "Apple Silicon Mac. Best first fine-tune."
        ),
        "fuse_base": "mlx-community/Llama-3.2-1B-Instruct-bf16",
    },
    {
        "repo": "mlx-community/Qwen2.5-0.5B-Instruct-4bit",
        "label": "Qwen2.5 0.5B",
        "family": "Qwen",
        "params": "0.5B",
        "approx_disk_mb": 450,
        "note": (
            "Featherweight — smoke-test the whole loop (train, fuse, compare) "
            "in minutes. Quality floors out fast; great for the 10-20 iter ladder."
        ),
        "fuse_base": "mlx-community/Qwen2.5-0.5B-Instruct-bf16",
    },
    {
        "repo": "mlx-community/Qwen2.5-1.5B-Instruct-4bit",
        "label": "Qwen2.5 1.5B",
        "family": "Qwen",
        "params": "1.5B",
        "approx_disk_mb": 1000,
        "note": (
            "Strong multilingual base (30+ languages) at Llama-1B size — pick it "
            "for non-English datasets."
        ),
        "fuse_base": "mlx-community/Qwen2.5-1.5B-Instruct-bf16",
    },
    {
        "repo": "mlx-community/gemma-3-1b-it-4bit",
        "label": "Gemma 3 1B",
        "family": "Gemma",
        "params": "1.0B",
        "approx_disk_mb": 850,
        "note": (
            "Google's small line — tidy instruction style, similar footprint to "
            "Llama 1B. A good second opinion for the same dataset."
        ),
        "fuse_base": "mlx-community/gemma-3-1b-it-bf16",
    },
    {
        "repo": "mlx-community/Llama-3.2-3B-Instruct-4bit",
        "label": "Llama 3.2 3B",
        "family": "Llama",
        "params": "3.0B",
        "approx_disk_mb": 1900,
        "note": "The quality bump when the Mac has RAM to spare (16 GB+).",
        "fuse_base": "mlx-community/Llama-3.2-3B-Instruct-bf16",
    },
    {
        "repo": "mlx-community/Qwen2.5-3B-Instruct-4bit",
        "label": "Qwen2.5 3B",
        "family": "Qwen",
        "params": "3.0B",
        "approx_disk_mb": 1900,
        "note": (
            "Best multilingual quality under 4B — punchy on reasoning; needs a "
            "16 GB+ Mac like Llama 3B."
        ),
        "fuse_base": "mlx-community/Qwen2.5-3B-Instruct-bf16",
    },
    {
        "repo": "mlx-community/gemma-3-4b-it-4bit",
        "label": "Gemma 3 4B",
        "family": "Gemma",
        "params": "4.0B",
        "approx_disk_mb": 2400,
        "note": (
            "The heaviest pick in the catalog — highest ceiling, slowest runs. "
            "Aim it at a mature dataset (200-400 iters), not a smoke test."
        ),
        "fuse_base": "mlx-community/gemma-3-4b-it-bf16",
    },
]

# repo -> entry (first match wins; repos are unique — a test pins that).
BY_REPO: dict[str, dict] = {m["repo"]: m for m in CATALOG}

# 4-bit training repo -> bf16 fuse twin (consumed by training/export.py; the
# fallback for unmapped models lives THERE and stays honest — unknown full-
# precision models are their own fuse base).
FUSE_MAP: dict[str, str] = {
    m["repo"]: m["fuse_base"] for m in CATALOG if m["fuse_base"]
}

# Families for error wording — lower-case, stable order of first appearance.
FAMILIES: list[str] = list(dict.fromkeys(m["family"].lower() for m in CATALOG))


def is_supported(repo: str) -> bool:
    """True when repo is a catalog entry (exact, case-sensitive — HF ids are)."""
    return repo in BY_REPO


def normalize_repo(repo: str | None) -> str:
    """Trim; an empty/whitespace value means 'whatever the default is'."""
    cleaned = (repo or "").strip()
    return cleaned or DEFAULT_REPO


def supported_list() -> str:
    """One-line human list for 400 details: llama 1B/3B, qwen ..., gemma ..."""
    return ", ".join(f"{m['label']} ({m['family']})" for m in CATALOG)
