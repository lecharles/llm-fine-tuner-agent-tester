# Roadmap

Phased delivery plan LLM Fine Tuner & Agent Tester app. 
Working plan: where we are, what is next, and what is parked.

> **Reconciled 2026-12-27 (S121, commit-train lane).** Every box flipped below
> cites the slice (S##) that shipped it, read back off the tree at write time.
> Boxes that remain open are open because the *work is not done* or because it
> is **Mac-session debt** — those point at `docs/MAC-VERIFY.md` (the GA gate)
> or the `docs/COMMIT-TRAIN-DECEMBER.md` DRAFT rows awaiting Carlos's GO.
> A checked box here is never a claim that a Mac has verified something.

## Status

- [x] Phase 0: Planning
- [x] Phase 1: Backend foundation
- [x] Phase 2: Training
- [x] Phase 3: Dataset generation
- [x] Phase 4: Compare chat
- [ ] Phase 5: Polish and deploy — 7 of 8 boxes done (S17–S21); open: README *screenshots* (Mac-session debt, S87 DRAFT row)
- [ ] Phase 6: Fluid hybrid experience — 4 of 6 boxes done (S23–S26, S49–S50); open: ADR-001 sign-off (#25) and the fresh-install end-to-end tick (Mac board)

## Phases

### Phase 0: Planning

- [x] README with key terms
- [x] ERD (diagram plus doc)
- [x] User stories (table with status column)
- [x] Wireframes for the main pages

### Phase 1: Backend foundation

- [x] FastAPI skeleton, running locally
- [x] Swagger UI auto-generated at /docs, ReDoc at /redoc
- [x] Database wired via SQLAlchemy — **SQLite**, not the planned PostgreSQL: the app ships `sqlite:///~/.llmtuner/app.db` (Postgres only if a `DATABASE_URL` is explicitly provided; decision recorded at S120's ARCHITECTURE.md truth-sync — the "PostgreSQL" line here was September planning that never shipped as written)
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

- [x] Visual theme and cohesive layout. DONE (S17–S19 theme passes over the finished app; S101 closed it with the system/light/dark cycle, pre-login theme paint, and themed docs pages)
- [x] Accessibility pass (WCAG AA). DONE (S19: scripted WCAG contrast math across both themes, `--focus-ring` token, skip-link + `#main-content` landmark, every form label associated, `role="alert"` on error paths; since then keyboard-first surfaces keep the rule — S30 focusable hints, S68 palette navigation, S102 tabbable TOC. A further full sweep of everything since S19 is drafted as S90 pending GO)
- [x] Link-based navigation. DONE (S19 audit — router `<Link>`s replace onClick-navigate; the app is BrowserRouter all the way down, deep links incl. `/guides#…` anchors work)
- [x] Deploy the web shell online (training stays local, Apple Silicon requirement). DONE (S21 first deploy + `docs/PUBLIC-INSTANCE.md`; live at :8090 with the S55 restart runbook; training 425s on the VPS by design and rides the bridge to a Mac instead)
- [x] Apply theme.css (the parked design system) over the finished, working app. DONE (S17 foundation → S18 shared components → S19 AA tokens; the whole UI reads one token set, light+dark)
- [x] Styled components built in this pass: ConfirmDialog, Thinking / VU-meter loading indicator, nicer iters number input, cleaner status labels. DONE (S17: sentence-cased status badges via shared `displayStatus` + iters ±50 stepper with 20/300/1000 preset chips; S18: shared `ConfirmDialog` on every destructive path — `window.confirm` gone — and the CSS `VuMeter` loader on every wait, reduced-motion aware)
- [x] Logged-in-user display: current user in the nav via GET /api/auth/me, logout in a small user menu (Linear-style). DONE (S20: `UserMenu.tsx` in the sidebar — display name + email from `/auth/me`, sign-out)
- [ ] README screenshots and the deployed-app link. HALF LANDED (S118: README rewritten for v0.2 with the deployed-app link; the authenticated *screenshots* — pairing sheet, Mac-job card, Settings, ⌘K — are Mac-session debt, parked with S87 DRAFT + `docs/SCREENSHOTS.md`)

### Phase 6: Fluid hybrid experience

The product gap. Today the only way to run the app is to run the repo, and the experience is
disjointed: one part of the web app is online, training and models are local, and nothing ties
them together. North star: as easy to use as any web app, but the compute and the user's data
live on the user's own machine.

- [ ] Architecture decision: hybrid (online web shell + local companion) versus full local-first. **PRACTICALLY DECIDED, FORMALLY UNSIGNED** — `docs/ADR-001` recommends hybrid and the entire Phase 6 build (S23–S26, S49–S50, S113) shipped *as* hybrid; only Carlos's sign-off on issue #25 keeps this box open (GITHUB-ISSUES #25 "genuinely open").
- [x] macOS installer: one command or one file that places the local runtime on the user's Mac. DONE (S23: `install/macos.sh` curl|bash + double-clickable `macos-installer.command`; S70 swept the installer to the post-S54 stack; Mac-board verification rides row 5 of `docs/MAC-VERIFY.md`)
- [x] Local companion: receives web-app requests and drives CLI/bash training, fuse, export, and local serving. DONE (S24 skeleton → S49 paste-pairing → S50 train handoff with streamed loss → S110 artifact reporting → S113 fuse/serve doors → S115 fuse paper trail; protocol `llmtuner-companion/0`, docs/BRIDGE.md; Mac-board rows 6/12–14/19–21 cover the chain)
- [x] Opt-in bridge: explicit "Do you accept?" permission before the web app uses the user's hardware, scoped and revocable. DONE (S25 consent hub + scoped grants; S49 one-shot pairing token (never in argv/history); S64 revoke from Settings kills the live socket; S50/S113 doors check the DB grant BEFORE dispatching)
- [x] Data model split: user memory, models, and training artifacts stay local; the hosted side keeps only account and metadata. DONE (S26 drew the split — adapters/fused/GGUF never leave the Mac; S104 made it provable and reversible: `GET /api/auth/export` ships the FULL hosted story as one JSON document (metadata + text only — never password or bridge token hashes) and `DELETE /api/auth/account` (password-confirmed) makes the hosted side forget everything it owns; S105 wired both into Settings → Your data.)
- [ ] End-to-end fluid path: sign in, dataset, train, export, compare from a fresh install without touching a terminal. **LAST MILE ONLY** — every leg ships and DEMO Script C rehearses the chain; what remains is proving it on a *fresh* Mac from the S23 installer with zero terminal (board rows 4/5/15 + DEMO Script C are the evidence Carlos ticks; S73's docs v3 refresh was written for exactly this run).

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
- [x] Styling pass: apply the theme over the finished app (see Phase 5 and Brand and design). DONE (S17–S19; every later slice inherits the token system — S101 theme cycle, S100 themed docs, S102 handbook)

### Presentation and demo prep (before Tuesday)

> **Historical (S121):** this list prepped the September pitch (pre-v0.1.0);
> the current rehearsal ground is `docs/DEMO.md` v3 (Scripts A–C) plus
> `docs/QUICKSTART.md`. Kept for the record, boxes left as they stood.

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
- [x] Learning rate. DONE (S33 bounds-checked schema column + S34 Advanced disclosure on Train; blank = mlx default). Context length still parked with the rest.
- [x] LoRA rank, alpha. DONE (S33/S34 — rank 1–128 with 4/8/16/32 chips, alpha 1–256, passed to `build_lora_command`, echoed on the run card meta). Dropout, target modules, number of layers: still parked.
- [ ] Batch size, gradient accumulation, gradient checkpointing (memory levers, matter more for the 3B)
- [ ] RS-LoRA and LoftQ: verify mlx-lm support first, these may be out of scope for the mlx-lm engine
- [x] Keep the default flow simple, iters as the single training knob, per the "easy as a guitar tuner" value prop. DONE (S34's panel is collapsed-by-default disclosure; S103's catalog picker still lands on Llama 3.2 1B; the S71 starter demo trains at a sane default with zero config)

### Training run visibility

- [x] A clear, simple overview of training runs and their status (queued, running, completed, failed), easy to scan at a glance. DONE (S35 history endpoint + S36 /history table with sentence-cased badges; S59 serialization + S109 "in line · #N" queue chips close the queued story)
- [x] Live status and loss for the current run, plus a history view of past runs (match Current Run and History tabs in the reference UI). DONE (live 2 s status polling on the Train card is original golden-path; S11 loss parse feeds both views; S36 History replays any past run's curve from its saved train.log with S51 axis labels/tooltips; S112 explains failed past runs in place)

### Repo strategy

This repo is the flagship. Later, extract dedicated showcase repos.

- [ ] API Agents repo: clean API primitives and an SDK-style surface, developer experience focus
- [ ] API Infrastructure repo: enterprise controls (API keys and access control, rate limiting and spend limits, usage metering and cost dashboards, audit logs, data governance, identity flows such as SSO/SAML and SCIM, RBAC with admin tooling)

### Platform expansion

- [ ] React Native build for iOS and Android from the same core
- [ ] Native macOS app
- [ ] Swift refactor (long horizon)

### Brand and design

- [ ] Guitar-tuner motif: cartoony logo, VU meter, Fender Stratocaster styling, tuner needle. PART LANDED (S18: the `VuMeter` EQ-bars loader is the tuner-needle beat on every wait; S100: branded favicon + palette. Cartoony logo / Strat styling remain a design pass, not a lane slice)
- [x] Style the Swagger UI to match the app theme. DONE (S100: /docs renders the swagger-ui-dist@5 dark base plus a same-origin /docs.css overlay in the app palette, filter box and persistAuthorization on, JWT surviving reloads; /redoc carries the theme through Redoc.init — brand violet #7C74F2, app font stack, no download button).
- [ ] Polished, keyboard-first UI with tight spacing, a restrained palette, and purposeful motion. MOSTLY LANDED (restrained token palette S17–S19; keyboard-first shipped surfaces: ⌘K palette S68, focus-visible rings S19, tabbable TOC S102, reduced-motion freeze on the S18 loader; the final full sweep of everything post-S19 is the S90 DRAFT row)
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

- [x] Owner can mark a dataset public or private. DONE (S31: `visibility` column, migration `c3a9d57e2b41`, `PUT /api/datasets/{id}` Literal private|public; S32: ShareToggle pill on the Datasets table)
- [x] Owner can mark a fine-tuned model public or private. DONE (S31: same column on fine_tuned_models + `PATCH /api/fine-tuned-models/{id}/visibility`; S32: pill on the Models cards)
- [x] Read and list queries include public items from other users; writes stay owner-only. DONE (S31 owner-or-public reads + `GET /api/library`; S32 `/library` page; S53 public detail view — strictly read-only, "the library can never be a side door")
- [x] Authorization rule: read if owner OR public; create, update, delete if owner only. DONE (S31 rule across every router — private rows 404-no-leak to strangers; S72's fuzz matrix proves the invariant end to end, oracle-checked)
- [x] Supports the open-source, shareable spirit of the project. DONE (S31/S32 sharing + S53 detail + S61/S67/S68: anyone signed in can browse, search, and export public datasets — re-uploadable JSONL round-trip included)