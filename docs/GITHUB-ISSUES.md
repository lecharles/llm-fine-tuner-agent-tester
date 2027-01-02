# GitHub Issues — Full List

All bugs, features, and infrastructure work identified during the Sept 15 demo
run-through (#1–#20, plus the same-day reports #42–#46) and the ROADMAP Phase 5/6
decomposition (#21–#41).

**Reconciled 2026-11-14 (S57 lane run)** against three sources: the live GitHub
issue state (`api.github.com/repos/lecharles/llm-fine-tuner-agent-tester/issues`,
all 46 issues), the commit-train ledgers (`docs/COMMIT-TRAIN.md`,
`docs/COMMIT-TRAIN-NOVEMBER.md`), and repo records (MAC-VERIFY board, ROADMAP
checkboxes, commit bodies). This file is the index; issue bodies live at
`https://github.com/lecharles/llm-fine-tuner-agent-tester/issues/<N>`.

> **Re-reconciled 2027-01-02 (S135 lane run, self-drafted per rule 3).** The
> index slept while the train shipped past it: #38 (in-app guides) flipped to
> RESOLVED — S102 shipped `/guides`; #33 now cites BOTH explainer phases — S96's
> Ask AI landed; #37's "Swagger UI theming not started" was falsified by
> S100/S101; #16 became an honest PARTIAL after S118's README rewrite; #39
> cites the S103 trainable catalog; the test census moved 176 → **382**
> (re-run this morning, all green); upstream state re-verified live today —
> still exactly #18/#20/#24/#27 closed, no Bookkeeping flips were ever run.
> Standard carried over from S57 unchanged, plus the S121 rule: every flip
> cites its S##, and a flip here is never a claim that a Mac verified
> anything — the 21-row MAC-VERIFY board owns that. S121 had left this file to
> S93 DRAFT (awaiting GO); GO hasn't come, the December month passed, and the
> GA gate (January row S133) reads gate-facing docs — so the lane burns the
> index-sync half now rather than let the gate inherit a stale index.

## State legend

- **CLOSED (GitHub)** — already closed upstream.
- **CLOSED (signed off)** — work shipped and browser-verified; Carlos signed off
  on the H1/H3 checks (recorded on the S57 row of the November ledger). GitHub
  flip is a manual step — see *Bookkeeping* below (the lane has no issue-write token).
- **RESOLVED** — shipped by a train slice; GitHub issue still open upstream, flip pending.
- **MAC VERIFY PENDING** — code shipped and VPS-verified; the Apple-Silicon half
  waits on `docs/MAC-VERIFY.md` board #N.
- **PARTIAL / IN PROGRESS / DEFERRED / OPEN** — genuinely unfinished; the note says what remains.

## Index

| # | Title | State | Shipped in | Notes |
|---|-------|-------|-----------|-------|
| 1 | VPS login 401 despite valid credentials | **CLOSED (signed off)** | H1 (ledger `docs/COMMIT-TRAIN.md`) | Root cause was the stale :8090 process hanging browser-shaped POSTs carrying `Origin:` — NOT the original JSON-vs-form theory. Restart fixed it; form login 200 in ~0.24 s with and without Origin; Carlos browser-verified with hard refresh and signed off. GitHub flip pending (see Bookkeeping). |
| 2 | Compare: failed columns don't persist to history | RESOLVED | `1d56f87` + S75 (`a15e1ac`) | S75 added `chat_messages.status` (rev `b7d3f2a8c5e1`): failed columns persist as ⚠ rows, survive reload, and are excluded from history replay. The "column disabled after 2 fails" badge remains a ROADMAP compare-depth idea. |
| 3 | Ollama fallback doesn't auto-select a model | RESOLVED | S37 (`local_registry.py`) | 3-family recipe order (llama3.2 → phi4-mini → gemma3:4b); "fixed #3". `GENERATION_LOCAL_MODELS` override still honored. |
| 4 | Loss curve not shown in real-time | RESOLVED | S11 (+S51 polish) | train.log → `GET /api/training-runs/{id}/losses` → live dependency-free SVG on Train; axis labels + per-point tooltips in S51. |
| 5 | Compare: hosted columns can't swap for local models | RESOLVED | S13 | 5th optional "ollama" column (session `compare_ollama_model`, migration `5c8f2a1e9d34`) + hosted pickers. |
| 6 | Desktop app: `llmtuner app` floating window | MAC VERIFY PENDING | S2 (cli/) | `CODED — AWAIT MAC VERIFY` on the ledger; board recipe added by the S63 checkpoint — now **MAC-VERIFY #11** in `docs/MAC-VERIFY.md`. |
| 7 | Desktop app: menu-bar integration (rumps) | MAC VERIFY PENDING | S7 | Board #3. |
| 8 | Desktop app: icon pipeline (favicon → icns) | MAC VERIFY PENDING | S5 (`e0070ea`) | Board #1. |
| 9 | Desktop app: `.app` bundle identity | MAC VERIFY PENDING | S6 (`2eb9b32`) | Board #2. |
| 10 | Welcome/motivation page | RESOLVED | S4 (+S39) | `/welcome` + sidebar; empty-state/icon polish in S39. |
| 11 | Team lanes: service-token auth | RESOLVED | S8 | `API_SERVICE_TOKENS`, `GET /api/status`, `docs/TMUX-LANES.md`; the lane 403 rule still guards writes today (reused by S56). |
| 12 | Pytest suite | RESOLVED | S9 | 37 tests then; 176 at the S57 pass; **382 today (~44–48 s, re-verified 2027-01-02)** — the original <10 s budget is exceeded by backlog growth; S66 (11-16) pins a timing-budget assertion. |
| 13 | CI: GitHub Actions | RESOLVED | S10 | `.github/workflows` compileall + `import main` + pytest + npm build; README badge. Polish = S66. |
| 14 | Dataset import: CSV/JSONL upload | RESOLVED | S12 | multipart upload endpoint + "Import from file" on Dataset detail (2 MB/5000-pair caps). |
| 15 | Compare: hosted-column model pickers | RESOLVED | S13 | gpt-4o / gpt-5.5 / claude-sonnet-5 offered; per-session model choice surfaced in UI stays a ROADMAP box. |
| 16 | Docs: README rewrite + screenshots | PARTIAL (README done; shots = Mac debt) | S14 (+S39, +S118) | S118 (12-24) rewrote `README.md` end to end for v0.2 with the deployed-app link — the README half is fully shipped. The authenticated *screenshots* (pairing sheet, Mac-job card, Settings, ⌘K per `docs/SCREENSHOTS.md`) are Mac-session debt: S87 DRAFT awaiting GO (the S127 session kit, carried from S77, is its intake tool). Roadmap box marked HALF LANDED at S118/S121. Removed from the flip-pending list 2027-01-02 (S135) — flipping this issue shut would pre-claim the screenshot half. |
| 17 | Shared-instance hardening | RESOLVED | S15 + S44 | signup limiter, local_mode refusal, `docs/CREDENTIALS.md`, CSP headers, login throttle — all LIVE on :8090 since the S55 restart. |
| 18 | v0.1.0 release | **CLOSED (GitHub)** | `0d2a2a5` | tag v0.1.0 + notes; v0.1.1 followed (S45 `2697a48`); v0.2.0-rc tagged at the S74 close (12-01) — GA gate is the MAC-VERIFY board, see `docs/RELEASE-v0.2.0-rc.md`. The board re-synced 15→21 rows across S108–S116; the gate itself is January row S133 (GA-or-waive, DRAFT awaiting GO). VPS-provable halves of rows 15/16/18/19/20/21 burned with receipts at S122. |
| 19 | Commit train automation | ACTIVE (umbrella) | the lane itself | One visible commit per lane run since 09-16, with the honest census now in the 2026 roll-up: December closed at 31 commits over 26 of 31 days — its 5 no-commit days (12-09/13/16/19/28) were all caught the NEXT day (four as takeovers, zero left to rot); longest run 13 straight days from 11-06. October + November trains closed (S45, S74); December ran 30 rule-3 self-drafts (S96–S125) without waiting for GO and closed 12-31; the January ledger opened at S126 with DRAFT rows awaiting GO. Stays open until the v0.2.0 GA-or-waive call ships (S133). |
| 20 | VPS keepalive cron | **CLOSED (GitHub)** | H2 | `scripts/keepalive.sh`, flock-guarded 10-min tick; runbook + drift detector documented in S55. |
| 21 | Phase 5: theme pass + styled components | RESOLVED | S17 + S18 (+S101) | theme.css tokens, sentence-cased statuses, iters stepper/chips, ConfirmDialog, VuMeter; S101 (12-07) closed the ROADMAP box's rest — system→light→dark cycle, pre-login theme paint, themed docs pages. |
| 22 | Phase 5: accessibility (WCAG AA) | RESOLVED (S19 pass) | S19 | AA contrast both themes, `:focus-visible`, skip link, label associations, `role="alert"`. Keyboard-first surfaces since keep the rule (S30 focusable hints, S68 palette nav, S102 tabbable TOC); the FULL sweep of everything post-S19 is December DRAFT S90, carried to January as S132 — DRAFT rows never burned early (S63 precedent). |
| 23 | Phase 5: logged-in user display | RESOLVED | S20 | `UserMenu` via `/api/auth/me`, Linear-style popover. |
| 24 | Phase 5: deploy web shell online | **CLOSED (GitHub)** | S21 (`9ffec1a`) | Live at :8090; post-restart checklist (S55) re-verified health/UI/SPA/CSP. |
| 25 | Phase 6 ADR: hybrid vs local-first | OPEN — sign-off pending | S22 (ADR-001 `7373223`) | Status still **Proposed** even though Option A was implemented (S23–S26, S49–S50, S113 all shipped hybrid). ROADMAP records it PRACTICALLY DECIDED, FORMALLY UNSIGNED (S121) — the only key still missing is Carlos's signature on this issue. Formal sign-off gates platform expansion: S42/S43 findings land here, RN/Swift builds stay deferred until signed. |
| 26 | Phase 6: macOS installer | MAC VERIFY PENDING | S23 (`01d66cf`) | Board #5; S70 swept the installer to the post-S54 stack. |
| 27 | Phase 6: local companion runtime | **CLOSED (GitHub 10-13)** | S24 (`aa749ac`) | `--self-test` PASS on VPS; the real darwin/arm64 half still rides board #6 — note the early close. |
| 28 | Phase 6: opt-in hardware bridge | MAC VERIFY PENDING | S25 (`f42a8de`) + S49 + S50 + S113 | Board #7 plus the chain that shipped after: #12 pairing, #13 train handoff, #19 bridge memory (S110), #20 fuse/serve doors (S113), #21 fuse paper trail (S115) — all with numbered recipes on the board, all still needing the Apple-Silicon session. Revoke-kills-live-socket proven VPS-side at S64. |
| 29 | Phase 6: data model split | MAC VERIFY PENDING | S26 (`5ae26cf`) + S104 | Board #8; device_artifacts ledger + `/api/bridge/artifacts`; S104 made the hosted half provable + reversible (`GET /api/auth/export` + password-confirmed `DELETE /api/auth/account`, wired into Settings at S105). |
| 30 | Phase 6: fluid end-to-end path, no terminal | OPEN — last mile only | S23–S26, S49–S50, S113 | Every leg ships and DEMO Script C rehearses the chain (ROADMAP: LAST MILE ONLY, S121). What remains is the *fresh-Mac* zero-terminal proof — board #4/#5/#15 are the evidence, plus S16's Script-A E2E; the VPS-provable halves were burned with receipts at S122. S71 (11-27) seeds the first-run demo dataset. |
| 31 | Generation UX: auto-fill use-case prompt | RESOLVED | S27 | Zero-LLM templates, owner-scoped, never writes; "Suggest" on Dataset detail. |
| 32 | Compare: parallelize four-way fan-out | RESOLVED | S28 | ThreadPoolExecutor fan-out with a thread-barrier test; stale ROADMAP checkbox fixed by S75. |
| 33 | Training error explainer | RESOLVED (both phases) | S29 + S96 + S112 | S29 shipped the 11-rule deterministic map + generic fallback under failed runs (`GET /{id}/explain`). S96 (12-02) shipped the LLM half this issue's title asks for: explicit **Ask AI** action, log tail secret-redacted + clipped before the generation ladder, rules-first merged answer with provenance badges, honest degradation when no provider answers, per-run cached so re-clicks never re-bill. S112 (12-18) put the shared `RunExplainer` in History so past failed runs explain themselves. ROADMAP box DONE (S96). |
| 34 | Sharing: public/private datasets + models | RESOLVED | S31 + S32 + S53 + S72 | visibility columns, ShareToggle UI, `/library`, read-only public detail at `/library/datasets/:id` with the 404-no-leak invariant — the invariant is now fuzz-oracle-proven end to end (S72) and public dataset export ships (S61/S67/S68). |
| 35 | Advanced training mode (hyperparameters) | PARTIAL | S33 + S34 | LoRA rank/alpha + learning rate shipped with bounds + UI; batch/grad-accum/dropout/target-modules and the `advanced_config` JSON column stay ROADMAP backlog. |
| 36 | Training run visibility + history | RESOLVED | S35 + S36 (+S51/S59/S109/S112) | `/history` page, per-run dataset/base/iters/final-loss, loss replay, log viewer; S51 axis labels + tooltips, S59 per-user serialization + S109 "in line · #N" queue chips close the queued story, S112 in-place failure explanations. |
| 37 | Brand pass: motif, Swagger theming, light/dark | PARTIAL | S39 (+S100/S101/S18) | **Swagger/ReDoc theming DONE** — S100 branded /docs (swagger-ui-dist@5 dark base + same-origin overlay, filter box, persistAuthorization) and S101 made the docs pages light-aware. Light/dark done end to end (S19 toggle, S101 system cycle). Motif PART LANDED (S18 `VuMeter` loader = the tuner-needle beat; S100 favicon+palette). Remaining: cartoony logo / Strat styling — a design pass, not a lane slice (ROADMAP Brand). |
| 38 | In-app guides | RESOLVED | S30 + S65 + S102 | S30 hover hints on Train/Dataset detail; S65 (11-19) extended the pattern to Library/History/Settings; S102 (12-08) shipped the thing this issue asked for — `/guides`, an in-app handbook: sticky TOC + nine long-form sections (loop, fine-tuning in plain words, dataset design, iters ladder + loss-curve reading, testing, export/serving, the Mac bridge, library/sharing, keyboard), sidebar + ⌘K + Welcome entry points, deep-linkable `/guides#g-…` anchors. ROADMAP Product-depth box DONE. |
| 39 | More model families beyond Llama 3.2 | RESOLVED | S37 + S38 + S103 | Generation-side: phi4-mini + gemma3:4b registry entries + 17 family/ladder tests. Training-side (the ROADMAP Product-depth ask): S103 (12-09) shipped the 7-repo trainable catalog across 3 families (Llama 3.2 / Qwen2.5 / Gemma 3, all HF-existence-smoked), `GET /api/training-runs/models`, the catalog gate refusing off-catalog repos, and a fuse map GENERATED from the same table; Mac proof rides board #17. |
| 40 | Repo extraction: API Agents + API Infrastructure | PARTIAL — deferred by ADR | S40 (ADR-002) + S41 | Landed as in-repo `backend/api_agents/` with the 4 import-cut rules + boundary tests; separate showcase repos deferred per the ADR. |
| 41 | Platform expansion: RN, native macOS, Swift | DEFERRED | S42 + S43 spike notes | Boards #9–#10 for the spikes themselves; real builds gated on #25 sign-off per the November ledger. |
| 42 | Training: failures are silent | **CLOSED (signed off)** | H3 + `b99776d` + S29 + S36 | `except Exception as e` + error column (migration `3b7c1d9f4a2e`) + 425 MLX preflight + red error box; fuse.log tail appended (`b99776d`); explain cards (S29) and log viewer (S36). Carlos eyeballed the red box on run #1 and signed off. GitHub flip pending. |
| 43 | Compare: cap all columns at ~150 words | RESOLVED | H4 | Single `ANSWER_CAP` system prompt on all columns; the check rides board #4 ("every answer ≤ ~150 words" in DEMO Script A). |
| 44 | Docs/UX: 200–400 iters recommended | RESOLVED | H4 + QUICKSTART | `docs/QUICKSTART.md` iteration tiers (10-20 smoke / 200-400 recommended / 500+ deep); S71 wires the Welcome CTA into it. |
| 45 | Generation: pre-flight status + fast-fail dead providers | MAC VERIFY PENDING | `69b7d31` | `GET /api/generation/status` + ladder break on account-level errors + 60 s timeouts; VPS half live, the Mac check in the issue body still unrun (fold into board #4's E2E). |
| 46 | Training: fuse stage fails (exit 1) silently | OPEN — RCA pending (trail now auto-captured) | `b99776d` (no longer silent) + S115 | Backend train path: fuse.log tail persisted on failed runs + `scripts/collect-run-logs.sh`. Bridge path (S113 door) gap closed at S115: every dispatched fuse now leaves a bounded `fuse-attempts.log` record in the Mac run folder (outcome, timestamp, rc, clipped stdout+stderr, timeout partials included) and the job-card failure detail carries the `fused_model/fuse.log` tail — the real mlx reason, not the exit-code shrug. Awaiting the next real Mac fuse failure to actually do the RCA; paste-safe evidence ships. The Mac-side proof is pinned on the board as **#21** (recipes synced out of the December ledger by S116) — it rides #20's tail and must be ticked before prune (#18). |

## Bookkeeping — GitHub flips owed

The lane commits via SSH and has **no issue-write token**, so upstream flips are
one-time manual steps for Carlos (or a future run with `gh auth`):

```bash
# the two signed-off browser-verify issues (S57 close-out):
gh issue close 1  --comment "H1 browser-verified, signed off — see S57/docs/GITHUB-ISSUES.md"
gh issue close 42 --comment "H3 browser-verified (red box on run #1), signed off — see S57/docs/GITHUB-ISSUES.md"
# the 23 train-resolved issues (list re-cut 2027-01-02 by S135: +38 /guides, −16 which
# moved to PARTIAL so its screenshot half is never pre-claimed):
for i in 2 3 4 5 10 11 12 13 14 15 17 21 22 23 31 32 33 34 36 38 39 43 44; do
  gh issue close $i --comment "Shipped by the commit train — see docs/GITHUB-ISSUES.md (S57 + S135 reconciliations)"
done
```

**Re-verified against `api.github.com` on 2027-01-02 (S135):** still exactly
**#18, #20, #24, #27** closed upstream — none of the flips owed since S57 were
ever run. The list above supersedes the S57 list (23 issues either way).

## Summary (post-reconciliation, 2026-11-14 · re-counted 2027-01-02 by S135)

- **Closed upstream:** #18, #20, #24, #27 → 4 (live-checked again 2027-01-02,
  `api.github.com` — unchanged since S57)
- **Closed here (sign-off recorded, flip pending):** #1, #42 → 2
- **RESOLVED by the train, flip pending:** 23 issues (see Bookkeeping — S135
  re-cut: + #38 /guides shipped by S102; − #16, moved to PARTIAL)
- **Shipped, Mac verify pending:** #6–#9, #26, #28, #29, #45 → 8 (board
  #1–#8 + #11; the S57 note "#6 has no board recipe yet" is retired — the S63
  checkpoint added it as **MAC-VERIFY #11**, and the board is now 21 rows wide
  after the S108–S116 syncs; #30's Mac legs ride #4/#5/#15, and rows 17–21
  cover shipped slices S103/S107/S110/S113/S115 that are not numbered issues)
- **Genuinely open threads:** #19 (umbrella, until the GA-or-waive call S133)
  · #25 (ADR sign-off — still the gating decision, six weeks on) · #30 (last
  mile: fresh-Mac zero-terminal run) · #16 (README screenshots half) · #35,
  #37, #40 (partials) · #41 (deferred by ADR) · #46 (RCA — evidence trail
  ships, awaits the first real Mac fuse failure) → 9

Sept's original "20 issues" estimate is superseded: #21–#41 were created as the
ROADMAP decomposition, #42–#46 as same-day demo-run reports.

**Priority order** (was: Sept 16–30 list) is now carried by the live ledger —
`docs/COMMIT-TRAIN-JANUARY.md` (December closed at S125; the November pointer
in the S57 pass is retired). The remaining threads above map to January rows:
Mac-session kit **S127** (#5–#9, #45, #16's shots), GA-or-waive gate **S133**
(#18/#19 closure, #25's shadow, #30's tick, #46), and #35/#40/#41 stay
ROADMAP backlog — nothing new is armed for them.
