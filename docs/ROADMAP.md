# Roadmap

Phased delivery plan LLM Fine Tuner & Agent Tester app. 
Working plan: where we are, what is next, and what is parked.

## Status

- [x] Phase 0: Planning
- [x] Phase 1: Backend foundation
- [x] Phase 2: Training
- [x] Phase 3: Dataset generation
- [x] Phase 4: Compare chat
- [ ] Phase 5: Polish and deploy
- [ ] Phase 6: Fluid hybrid experience

## Phases

### Phase 0: Planning

- [x] README with key terms
- [x] ERD (diagram plus doc)
- [x] User stories (table with status column)
- [x] Wireframes for the main pages

### Phase 1: Backend foundation

- [x] FastAPI skeleton, running locally
- [x] Swagger UI auto-generated at /docs, ReDoc at /redoc
- [x] PostgreSQL wired via SQLAlchemy
- [x] Migrations via Alembic
- [x] The seven entities from the ERD
- [x] JWT authentication
- [x] Full CRUD on owned entities (datasets and qa-pairs; other entities via feature behavior)
- [x] Ownership-based authorization

### Phase 2: Training (hero feature)

- [x] Fine-tuning via mlx-lm on Apple Silicon, QLoRA by default
- [x] Background job started from the API, status tracked on training_runs
- [x] Llama 3.2 1B default, 3B optional

### Phase 3: Dataset generation

- [x] Generate question-answer pairs from a plain-English use case description via an LLM API
- [x] Optional Hugging Face dataset import
- [x] Research spike: dataset selection
- [x] Research spike: prompt strategy for Q/A generation

### Phase 4: Compare chat

- [x] Four-way chat: fine-tuned model, its base model, and two hosted comparison models
- [x] Fine-tuned model served locally (mlx_lm.server; Ollama/GGUF is the long-term runtime)
- [x] Comparison models via hosted APIs

### Phase 5: Polish and deploy

- [ ] Visual theme and cohesive layout
- [ ] Accessibility pass (WCAG AA)
- [ ] Link-based navigation
- [ ] Deploy the web shell online (training stays local, Apple Silicon requirement)
- [ ] Apply theme.css (the parked design system) over the finished, working app
- [ ] Styled components built in this pass: ConfirmDialog (replaces the temporary no-confirm delete), a Thinking / VU-meter loading indicator (guitar-tuner needle, used wherever there is a wait), a nicer iters number input, cleaner status labels
- [ ] Logged-in-user display: show the current user in the nav via GET /api/auth/me, logout in a small user menu (Linear-style)
- [ ] README screenshots and the deployed-app link

### Phase 6: Fluid hybrid experience

The product gap. Today the only way to run the app is to run the repo, and the experience is
disjointed: one part of the web app is online, training and models are local, and nothing ties
them together. North star: as easy to use as any web app, but the compute and the user's data
live on the user's own machine.

- [ ] Architecture decision: hybrid (online web shell + local companion) versus full local-first (everything installed, UI opens in the browser, Ollama/Unsloth-style)
- [ ] macOS installer: one command or one file that places the local runtime on the user's Mac
- [ ] Local companion: receives requests from the web app and drives CLI/bash-level training, fuse, export, and local model serving on the user's machine
- [ ] Opt-in bridge: explicit "Do you accept?" permission before the web app uses the user's hardware, scoped and revocable
- [x] Data model split: user memory, models, and training artifacts stay local; the hosted side keeps only account and metadata. DONE (S26 drew the split — adapters/fused/GGUF never leave the Mac; S104 made it provable and reversible: `GET /api/auth/export` ships the FULL hosted story as one JSON document (metadata + text only — never password or bridge token hashes) and `DELETE /api/auth/account` (password-confirmed) makes the hosted side forget everything it owns; S105 wired both into Settings → Your data.)
- [ ] End-to-end fluid path: sign in, dataset, train, export, compare from a fresh install without touching a terminal

### Frontend (React, TypeScript, Vite) — DONE (unstyled golden path)

- [x] Scaffold Vite plus React plus TypeScript
- [x] API client (fetch wrapper, JWT attach, 401 handling) plus a Vite dev proxy
- [x] App shell: React Router, nav, protected routes
- [x] Auth: login and signup, real token round-trip
- [x] Datasets: full CRUD in the UI (create, read, edit pre-filled, delete)
- [x] Dataset detail: browse and edit QA pairs, edit the use-case prompt, generate pairs, import from a preset
- [x] Train: config form, start a run, live status polling
- [x] Models: read-only list of fused models
- [x] Compare: four-column screen, lazy session, model picker, fan-out replies, multi-turn transcript
- [x] Backend addition: read-only fine-tuned-models endpoint (list plus get), needed for Models and Compare
- [ ] Styling pass: apply the theme over the finished app (see Phase 5 and Brand and design)

### Presentation and demo prep (before Tuesday)

- [ ] Pre-stage demo data and tokens for a flawless live run
- [ ] Generate a geography dataset and fine-tune on it, to demo the fine-tuned vs untuned divergence live (la Ville Rose / Dominican Republic capital)
- [ ] Rehearse the demo path end to end
- [ ] FastAPI pitch in three bullets
- [ ] React and TypeScript pitch in three bullets
- [ ] Aha moments to highlight (from the learning journal)
- [ ] Five-minute presentation flow

## Backlog and parking lot

Ideas captured so they are not forgotten. Not scheduled for MVP.

### Advanced training mode

Expose the full hyperparameter surface behind an Advanced panel, stored in an advanced_config JSON column on training_runs.

- [ ] Training method selection: QLoRA 4-bit (default), LoRA 16-bit, full fine-tune, continued pretraining, mapped to what mlx-lm supports (4-bit base, fp16 base, --fine-tune-type full, text-format data)
- [ ] Learning rate, context length (max sequence length)
- [ ] LoRA rank, alpha (scale), dropout, target modules, number of layers
- [ ] Batch size, gradient accumulation, gradient checkpointing (memory levers, matter more for the 3B)
- [ ] RS-LoRA and LoftQ: verify mlx-lm support first, these may be out of scope for the mlx-lm engine
- [ ] Keep the default flow simple, iters as the single training knob, per the "easy as a guitar tuner" value prop

### Training run visibility

- [ ] A clear, simple overview of training runs and their status (queued, running, completed, failed), easy to scan at a glance
- [ ] Live status and loss for the current run, plus a history view of past runs (match Current Run and History tabs in the reference UI)

### Repo strategy

This repo is the flagship. Later, extract dedicated showcase repos.

- [ ] API Agents repo: clean API primitives and an SDK-style surface, developer experience focus
- [ ] API Infrastructure repo: enterprise controls (API keys and access control, rate limiting and spend limits, usage metering and cost dashboards, audit logs, data governance, identity flows such as SSO/SAML and SCIM, RBAC with admin tooling)

### Platform expansion

- [ ] React Native build for iOS and Android from the same core
- [ ] Native macOS app
- [ ] Swift refactor (long horizon)

### Brand and design

- [ ] Guitar-tuner motif: cartoony logo, VU meter, Fender Stratocaster styling, tuner needle
- [x] Style the Swagger UI to match the app theme. DONE (S100: /docs renders the swagger-ui-dist@5 dark base plus a same-origin /docs.css overlay in the app palette, filter box and persistAuthorization on, JWT surviving reloads; /redoc carries the theme through Redoc.init — brand violet #7C74F2, app font stack, no download button).
- [ ] Polished, keyboard-first UI with tight spacing, a restrained palette, and purposeful motion
- [x] Light mode and dark mode. DONE (S19 shipped the token system + a binary toggle; S101 closed the rest — a system/light/dark cycle that follows prefers-color-scheme, paints the saved theme on the auth screens before login, and carries the resolved theme into the branded /docs + /redoc pages).

### Product depth

- [x] In-app guides explaining fine-tuning, dataset design, hyperparameters, export, and testing. DONE (S102: a `/guides` handbook page inside the shell — sticky TOC + nine long-form sections (the loop, fine-tuning in plain words, dataset design, the iters ladder and loss-curve reading, testing in Compare, export/serving, the Mac bridge, library/sharing, keyboard shortcuts), each with an actionable teal tip line; reachable from the sidebar and the ⌘K "Go to" list; deep-linkable via `/guides#g-<section>` anchors (BrowserRouter, so the hash is in-page)).
- [x] Additional small model families beyond Llama. DONE (S103: `backend/training/models.py` is the trainable base-model catalog — Llama 3.2 1B/3B plus Qwen2.5 0.5B/1.5B/3B and Gemma 3 1B/4B, every entry a 4-bit MLX repo with a verified bf16 fuse twin (all repo ids existence-smoked against the HuggingFace API); `GET /api/training-runs/models` serves it, `export.py`'s fuse map is GENERATED from the same table (no drift), POST /api/training-runs refuses off-catalog repos with the list in the error (400, before the 425 preflight), and Train's new base-model picker shows label · params · ~disk with a per-family hint — families, sizes and honest notes where "Llama only" used to be.)

### Generation and dataset UX

- [x] Auto-fill the use-case prompt from the dataset name and description: when the prompt is empty, pre-populate the generation prompt editor with a draft built from the dataset's name and description, so a well-described dataset is ready to generate from with little or no typing (the description often already reads as a usable prompt). Editable and non-destructive before saving. DONE (S97: opening a dataset with no saved prompt auto-drafts the S27 starter into the box; typing beats the draft, nothing is written until Save prompt, failures stay silent with the manual Suggest path intact).

### Compare chat depth

Enhancements to the test-agent chat, captured post-MVP.

- [x] Multi-turn conversation: each column threads its own history (shared user turns plus only its own replies) so the compare is a real chat, not one-shot prompts. DONE; context-window management DONE (S99: each column replays only its newest 8 stored turns under a 12 000-char budget — oldest evicted first, the newest turn never dropped, the system line always rides; the turn response reports `context_trim` per column and Compare says so in plain words — the stored transcript is never trimmed, only the model's replay).
- [x] Surface per-column errors in the response and UI instead of silently skipping a failed column (needs an error or status field on chat_messages). DONE (S75: status column + persisted error rows excluded from history replay; ⚠ bubble now survives reload).
- [x] Per-session model choice surfaced in the UI (compare_model_a and compare_model_b are already stored on the session). DONE (S98: `GET /api/chat-sessions` lists newest-first with the stored picks + a `message_count`; Compare gained a recent-compares chip strip that resumes any past compare — transcript, leaderboard and pickers restored from the session row — plus a session line showing what the live transcript actually used, with honest flags for pending picker switches and deleted fine-tuned models).
- [x] Parallelize the fan-out: call the four backends concurrently instead of sequentially, to cut response latency. DONE (S28 — ThreadPoolExecutor in api_agents/chat/compare.py; this box was stale).

### Training error explainer

When a training or fuse run fails, feed the backend log to an LLM and return a plain-language
explanation of what went wrong and how to fix it, shown in the UI instead of a raw traceback. Fits
the product's whole thesis: it abstracts something brutally technical, so it should explain failures,
not dump them. New backend endpoint plus an LLM call plus UI. A post-MVP differentiator.

- [x] DONE in two phases: S29 shipped the deterministic rule map (GET /explain, "What this probably
  means" cards); S96 added the LLM escalation — explicit "Ask AI" action, the failure text
  secret-redacted and tail-clipped before it reaches the generation ladder, rules-first merged
  answer with provenance badges, honest degradation when no provider can answer.

### Sharing and visibility

- [ ] Owner can mark a dataset public or private (is_public flag on datasets)
- [ ] Owner can mark a fine-tuned model public or private (is_public flag on fine_tuned_models)
- [ ] Read and list queries include public items from other users; writes stay owner-only
- [ ] Authorization rule: read if owner OR public; create, update, delete if owner only
- [ ] Supports the open-source, shareable spirit of the project