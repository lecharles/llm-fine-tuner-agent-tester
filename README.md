# LLM Fine Tuner & Agent Tester

[![CI](https://github.com/lecharles/llm-fine-tuner-agent-tester/actions/workflows/ci.yml/badge.svg)](https://github.com/lecharles/llm-fine-tuner-agent-tester/actions/workflows/ci.yml)

**New here?** Install in one command and train your first model: see [Quickstart](docs/QUICKSTART.md). Team instance: http://76.13.122.86:8090 (generate, search, compare — and train on any paired Mac — online; the weights never leave the machine that made them).

Fine-tune a small open-weights LLM as easily as tuning a guitar, then test it side by side against other models. Local-first, built for Apple Silicon: pick a model from the catalog, build or import a Q&A dataset, train a QLoRA adapter on your own Mac — from the web app, over an explicit opt-in companion bridge — fuse and export it for Ollama, and compare the tuned result against its untuned base and hosted models in multi-way chat, with a live loss curve, persisted 👍/👎 leaderboards, and a failure explainer that never leaves a red run silent.

Current release: **v0.2.0-rc** ([notes](docs/RELEASE-v0.2.0-rc.md) · [changelog](CHANGELOG.md)). GA cuts when the [Mac-verify board](docs/MAC-VERIFY.md) closes.

## What you can do today

- **Accounts & privacy.** Sign up, sign in, per-user ownership of every dataset, run, and session. The Settings page surfaces the real auth state (who you are, how your token expires, what your display name does), password change, and every bridge grant with one-click revoke. A service-token lane mode lets automation agents act per-lane against `GET /api/status` and the API (see [TMUX-LANES](docs/TMUX-LANES.md)).
- **Datasets.** Build Q&A pairs by generating them from a plain-English description (fallback ladder: Claude → OpenAI → local Ollama → splash), importing from Hugging Face, or uploading a CSV/JSONL/TSV file. New accounts arrive with a 10-pair starter demo already seeded — train the smoke loop before typing anything. Dedupe and cross-dataset merge ship with dry-run previews; export as **JSONL** (the importer's own dialect, round-trip proven) or **ShareGPT** for LLaMA-Factory-style tools. Full-text search (SQLite FTS5, stemming + prefix) covers your datasets, pairs, and public ones — from the Datasets page or the **⌘K palette** anywhere in the shell.
- **Training.** QLoRA on Apple Silicon via MLX, with a seven-model catalog across three families (Llama 3.2, Qwen2.5, Gemma 3; 0.5B–4B) — one size knob, `iters` as the single training dial. Runs are serialized per user with live queue positions; the loss curve carries axis labels and per-point tooltips; a finished run's failure explains itself — rule cards first, an explicit *Ask AI* escalation second (secret-redacted, tail-clipped logs), on the live card **and** in History for every past run. Terminal runs and models prune with cascade — disk goes, history stays. On the VPS build, local training refuses with an explicit 425 — the bridge below is how you train from the web.
- **The Mac bridge.** Pair once: mint a scoped token on the Bridge page, paste it into `llmtuner companion --pair` (the token never lives in argv or shell history). Scopes (status / train / fuse / export / serve) are explicit and revoke kills the socket on the spot. From the web you can then **Train on this Mac** (loss streams back into the job card), **Fuse on this Mac** — including from the durable artifact-ledger row after a hub restart — and **Pull into Ollama** on the Mac. The Bridge page remembers: recent Mac jobs replay live, and *What lives on your Mac* lists device artifact pointers (sizes, paths, hashes for small files — bytes never move). Failed fuses leave a bounded `fuse-attempts.log` so issue reports carry real evidence. Full story: [docs/BRIDGE.md](docs/BRIDGE.md).
- **Compare.** Side-by-side chat columns: your fine-tuned model, its untuned base, an OpenAI model, an Anthropic model, and any installed Ollama model — each with a per-column model picker. Answers are capped under 150 words so comparisons stay crisp; long sessions auto-trim each column's replayed context (with an in-app tell of what was dropped and why). Ratings (👍/👎) persist server-side with a live session leaderboard, recent compares resume with their stored picks and transcript, and a column's failure survives reload as a visible ⚠ instead of vanishing.
- **Library.** Share datasets and fine-tuned models publicly: read-only detail pages with owner profiles and bounded previews; a private row never leaks through the shared doors, public never means writable.
- **Shell & theme.** Light / dark / system theme — painted on the login screen too, and the API reference follows it: branded Swagger UI and ReDoc at `/docs` and `/redoc`. Keyboard-first navigation (⌘K), an in-app `/guides` handbook (nine sections, from the training loop to loss-curve reading), and contextual hint bubbles on every new surface.
- **Desktop niceties (Mac).** `llmtuner up` (checks, migrations, browser), `llmtuner doctor`, `llmtuner serve` (Modelfile generation + offline smoke + real `ollama create`), `llmtuner app` (floating browser-app window), `llmtuner bundle` (native `LLM Tuner.app`), `llmtuner menubar` (status extra).
- **Ops.** The VPS instance self-heals (flock-guarded keepalive, [restart runbook](docs/PUBLIC-INSTANCE.md)); nightly online SQLite backups rotate integrity-checked ([BACKUP](docs/BACKUP.md)); edge TLS is scripted with a Caddy decision on file ([EDGE-TLS](docs/EDGE-TLS.md)); request latency logs land in the same stream, with p50/p95 surfaced on `/api/status`.

## Install

### Mac (full pipeline)

```bash
curl -fsSL https://raw.githubusercontent.com/lecharles/llm-fine-tuner-agent-tester/main/install.sh | bash
llmtuner up        # checks, migrations, starts on http://localhost:8000, opens the browser
```

Requires Apple Silicon and ~10 GB free disk. The installer can take your Anthropic/OpenAI keys for generation and hosted compare — or skip them; the ladder falls through to local Ollama. A double-clickable `.command` installer ships alongside. Details: [Quickstart](docs/QUICKSTART.md).

### VPS / server (generate, compare, and drive paired Macs)

```bash
git clone https://github.com/lecharles/llm-fine-tuner-agent-tester && cd llm-fine-tuner-agent-tester/backend
pipenv install        # packages pinned in backend/Pipfile (CI mirrors them; see .github/workflows/ci.yml)
pipenv run uvicorn main:app --host 0.0.0.0 --port 8090   # env vars supply secrets; never commit them
```

The team instance keeps itself alive via `scripts/keepalive.sh` (cron, /health-gated) and runs local generation through Ollama — setup in [deploy/OLLAMA.md](deploy/OLLAMA.md). Training on this build refuses with a clear 425; run it on the Mac — locally or over the bridge.

## Quickstart loop

1. **Start** — sign up and the 10-pair starter demo is already waiting (or generate / import your own; `iters`: 10–20 to smoke, 200–400 for a real tune).
2. **Train** — on the Mac app, or from the web via *Train on this Mac* over the [bridge](docs/BRIDGE.md); watch the live loss curve move, and read past runs (with failure explainers) in History.
3. **Compare** — tuned vs base vs hosted columns, same question; rate the answers and the leaderboard settles the argument.
4. **Serve** — fuse and export for Ollama (`llmtuner serve --latest --create`), or hand the whole loop to the Mac bridge.

The full walkthrough is [docs/QUICKSTART.md](docs/QUICKSTART.md); the gated end-to-end script (Mac + VPS + bridge variants) is [docs/DEMO.md](docs/DEMO.md).

## Screenshots

Signed-in experience on the VPS team instance:

![Sign in](docs/screenshots/00-login.png)

![Sign up](docs/screenshots/01-signup.png)

The earlier gallery below predates the welcome page, live loss curve, file import, and the compare model pickers — the current shot list, the authenticated-gallery re-shoot recipe, and the Mac-session shot queue live in [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md):

![LLM Tuner](screenshots/1-llm-tuner.png)
![LLM Tuner](screenshots/2-llm-tuner.png)
![LLM Tuner](screenshots/3-llm-tuner.png)
![LLM Tuner](screenshots/4-llm-tuner.png)
![LLM Tuner](screenshots/5-llm-tuner.png)
![LLM Tuner](screenshots/6-llm-tuner.png)

## Tech stack

- Frontend: React, TypeScript, Vite
- Backend: FastAPI, Python, SQLAlchemy + Alembic, JWT auth, SQLite (+FTS5 search)
- Fine-tuning: MLX + mlx-lm with QLoRA (Apple Silicon)
- Bridge: FastAPI WebSocket hub + pure-Python companion (`websockets`), scoped consent grants
- Local runtime/format: GGUF, Ollama
- Tests: pytest — 382 green (`backend/.venv-smoke/bin/python -m pytest tests -q`), CI on every push (compile, `import main` smoke, pytest under the timing budget, frontend build + artifact upload)

### Key terms

- **QLoRA**: trains a small set of add-on weights on a quantized base model, so you can customize a big model in far less memory.
- **MLX**: Apple's ML framework that runs training/inference natively on Apple Silicon unified memory.
- **GGUF**: packaged model format local tools (like Ollama) load and run efficiently.
- **Ollama**: downloads and runs open-weights models locally.
- **Bridge**: the opt-in WebSocket link between the web app and your Mac, gated by a pasted pairing token and scoped grants.

## Docs map

- [Quickstart](docs/QUICKSTART.md) · [Demo scripts](docs/DEMO.md) · [Bridge](docs/BRIDGE.md) · [Architecture](docs/ARCHITECTURE.md) · [ERD](docs/ERD.md)
- [Design system](docs/DESIGN_SYSTEM.md) · [Wireframes](docs/WIREFRAMES.md) · [User stories](docs/USER_STORIES.md) · [Glossary](docs/GLOSSARY.md) · [Testing](docs/TESTING.md)
- [Public instance + runbook](docs/PUBLIC-INSTANCE.md) · [Backups](docs/BACKUP.md) · [Edge TLS](docs/EDGE-TLS.md) · [Credentials](docs/CREDENTIALS.md) · [Lanes](docs/TMUX-LANES.md)
- [Mac-verify board](docs/MAC-VERIFY.md) · [Issue index](docs/GITHUB-ISSUES.md) · [Screenshot pass](docs/SCREENSHOTS.md)
- [Changelog](CHANGELOG.md) · Commit train: [log](docs/COMMIT-TRAIN.md) · [November](docs/COMMIT-TRAIN-NOVEMBER.md) · [December](docs/COMMIT-TRAIN-DECEMBER.md) · Retros: [Oct](docs/RETRO-2026-10.md) · [Nov](docs/RETRO-2026-11.md)
- Research notes: [datasets](docs/RESEARCH_DATASETS.md) · [MLX](docs/RESEARCH_MLX.md) · Spikes: [React Native](docs/SPIKE-REACT-NATIVE.md) · [native macOS](docs/SPIKE-NATIVE-MACOS.md)

## Roadmap

Full plan in [docs/ROADMAP.md](docs/ROADMAP.md). What the old version of this paragraph still called "next" has shipped: the one-command macOS installer, the local companion, the opt-in bridge with train/fuse/serve handoffs, in-app guides, and the extra model families. What's actually next:

- **v0.2.0 GA** — the 21-row [Mac-verify board](docs/MAC-VERIFY.md) closes on hardware, then the tag moves from `-rc`.
- **Mobile & native** — React Native and native macOS: both spiked (board rows 9–10), waiting on a direction call (issue #25).
- **Scale-outs** — Postgres migration, multi-user training quotas beyond per-user serialization.
- **Parking lot** — advanced training mode (hyperparameter surface), password reset (needs an SMTP decision).

## About

A project built to go deeper on React, TypeScript, and FastAPI, for product engineering work on AI developer tooling.
