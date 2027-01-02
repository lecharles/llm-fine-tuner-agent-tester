# Commit Train — January 2027 (DRAFT — awaiting Carlos's GO)

Status: **opened 2027-01-01 by the S126 New-year opening** (self-drafted per
rule 3 — the December TODO calendar was exhausted: S96–S125 all DONE, S76–S95
all DRAFT pending GO and never burned early per the S63 precedent). Like
December's draft (S74 month close), **nothing here is armed**: rows flip
`DRAFT → TODO` only when Carlos gives the GO. Scheduling is unchanged — the
lane burns TODO rows oldest-first whose DATE is the previous calendar day
(UTC) or earlier, catch-up cap 3 rows per run, and when the calendar is
exhausted the lane self-drafts the next sensible slice from `docs/ROADMAP.md`
+ `docs/MAC-VERIFY.md` debt so the day never zero-pushes. Self-drafted burns
land as new rows at the bottom of THIS ledger (S75-in-November, S96+ in
December precedent).

Theme for the month: **GA or waive — decide v0.2.0 honestly.** The Mac-verify
board is 21 rows wide (S116 sync) and every VPS-provable half is already
burned with receipts (S122); what remains is Carlos's session or written
waivers. Everything else this month either closes a loop the December arc
carried (the S76–S95 backlog items whose month passed without GO) or ships
the product-depth slices the ROADMAP still owes.

## 2026 close — the train's own numbers (roll-up, receipts below)

This is the **roll-up**, not the annual retro: the full `docs/RETRO-2026.md`
draft skeleton stays S95's remit awaiting GO (S125 ruled its year-close
remit belongs to GO, not the lane — same ruling holds on Jan 1).

| Surface | 2026 number | Source |
|---|---|---|
| Repo age | first commit `6a36d2b` 2026-06-29 | `git log --reverse` |
| Commits in 2026 | **253** (Jun 20 · Jul 88 · **Aug 0** · Sep 46 · Oct 31 · Nov 36 · Dec 32) | `git log --since/--until` |
| Days with commits | 89 | `git log --date=short` census |
| Slices burned | **105 through 12-31** — S1–S45 (Sept–Oct, `COMMIT-TRAIN.md`) + S46–S75 (November, 30) + S96–S125 (December, 30, all self-drafted); S76–S95 remain DRAFT | the three ledgers |
| Tests | 46 (v0.1.0) → 121 (v0.1.1) → 272 (v0.2.0-rc) → **382** (year end) | release notes; re-verified 2027-01-01 |
| Tags | v0.1.0 · v0.1.1 · v0.2.0-rc | `git tag` |
| December cadence | 31 commits over 26 of 31 days; the 5 no-commit days (12-09, 12-13, 12-16, 12-19, 12-28) were all caught the NEXT day — four of them as interrupted-run takeovers (S104, S107, S110, S113, S122), zero left to rot in a working tree | December ledger |
| Streak into 2027 | 3 days closed 2026 (12-29 → 12-31), 4 and counting with today's commit; longest 2026 run measured off the census: **13 straight days from 11-06** (Nov 6 → Nov 18), flanked by December's two 8-day runs (12-01→12-08, 12-20→12-27) | `git log` day-set walk |

**New-year box receipts (run 2027-01-01, all green):**
- Backup on the wire, three scheduled runs running: `backup.log` holds one
  `backup_db: ok … integrity ok, keeping newest 14` line per day for
  `llmtuner-app-20261230-120002.db`, `-20261231-120001.db`, and
  `-20270101-120001.db` — the S123 cron line and the S124 timezone truth
  (`0 4 * * *` = 04:00 PT = 12:00 UTC on this `America/Los_Angeles` box)
  both confirmed a third time by the filenames' own UTC stamps.
- Drift detector green: uvicorn pid 1893 started **Dec 29 15:40 PT**, newer
  than the newest `backend/` commit (`3f16dcc` S113, Dec 20) and the newest
  `frontend/src` build (S117, Dec 23 — `dist/` built in that run, nothing in
  `frontend/src` newer); live openapi reports **0.2.0 / 54 paths**,
  `/health` `{"status":"ok"}`. No stale-build class since S122.
- Suite: **382 passed** (`backend/.venv-smoke/bin/python -m pytest tests -q`,
  43.97 s on the lane box).

## Ledger — January 2027

Rows below S127 are DRAFT. Carry-in rows re-state December DRAFT rows whose
*own month passed without GO*; if GO instead arms the December originals, the
matching carry-in is struck, not burned twice. The lane never burns DRAFT
early (S63 precedent) — the exception is the rule-3 self-draft class, which
by definition ships with its own burn.

| S# | DATE | Slice | Scope | MAC | STATUS |
|----|------|-------|-------|-----|--------|
| S126 | 01-01 (Fri) | New-year opening: the train finally has a 2027 calendar — `docs/COMMIT-TRAIN-JANUARY.md` drafted (DRAFT rows pending GO, carried-in backlog restated, GA-or-waive theme) + the 2026 annual roll-up with box receipts — SELF-DRAFTED per rule 3 (December TODO calendar exhausted: S96–S125 all DONE, S76–S95 all DRAFT pending GO and not burned early per S63 precedent; December closed without a month-close row because S95's remit awaits GO; the first day of 2027 must not zero-push) | docs/, repo (CHANGELOG.md) | - | DONE 2027-01-01 (lane run) — **this row**. Three files, zero code touched. **(1) This ledger**: opened with the 2026 roll-up table above (253 commits since `6a36d2b` Jun 29 — Jun 20/Jul 88/Aug 0/Sep 46/Oct 31/Nov 36/Dec 32; 89 commit-days; 105 slices burned; tests 46→121→272→382; three tags) + the New-year receipts (three consecutive scheduled backups incl. the first of 2027; drift detector green — process Dec 29 15:40 PT > newest backend/frontend commits; openapi 0.2.0/54 paths; `/health` ok). Eight DRAFT rows drafted (S127–S134): the carry-in backlog whose December months passed (S77→S127 Mac session kit, S83→S128 Search 3, S84→S129 Library 3, S89→S130 queue phase 2, S85→S131 TLS 0→1, S90→S132 a11y sweep), the **GA gate** (S92→S133, board 21-wide) and a month close (S134). August-0-commit gap recorded honestly. **(2) `docs/COMMIT-TRAIN-DECEMBER.md`** gained its `## Month closed` tail (30 burned, S76–S95 still DRAFT, pointer here). **(3) `CHANGELOG.md`** [Unreleased] truth-synced — header said twenty-nine (S96–S124) while S125–S126 shipped; now thirty-one (S96–S126), one Changed entry added (the record-of-the-record class), and the new ledger joined the header's ledger links. Verification: suite **382 passed** before the edits, re-run **382 passed** after (docs-only, unchanged); no `frontend/` files in the diff so the tsc/vite gates are moot; `crontab -l`/`backup.log`/`ps`/openapi receipts quoted verbatim above. DONE |
| S127 | 01-05 (Tue) | Mac session support kit (carried from December DRAFT S77): single-command verify script per board row 1→3 (`scripts/mac_verify.sh --row 1..3`) so Carlos ticks with one paste each; findings format + intake instructions at the top of `MAC-VERIFY.md` | scripts/, docs/ | • | DRAFT |
| S128 | 01-08 (Fri) | Search 3 (carried from December DRAFT S83): search the Compare transcripts + History — reuse `core/fts.py` DDL (third index pair or query-side union, lane decides from code), wire into the ⌘K palette groups | backend/, frontend/ | - | DRAFT |
| S129 | 01-12 (Tue) | Library 3 (carried from December DRAFT S84): model detail read page + owner profile line for shared MODELS (the S53 shape applied symmetrically); extend the S72 fuzz oracle to cover it | backend/, frontend/, tests/ | - | DRAFT |
| S130 | 01-15 (Fri) | Train queue phase 2 (carried from December DRAFT S89): queued (not refused) second run per user — bounded queue depth 3, the S59 position payload already exists, cancel endpoint, UI affordance on the run card | backend/, frontend/ | - | DRAFT |
| S131 | 01-19 (Tue) | Edge TLS phase 0→1 (carried from December DRAFT S85): Caddy on the loopback-rebind config from `EDGE-TLS.md`, executed against :8090 via the lane scripts (operator window or chown permitting; docs-only fallback records the exact commands + blockers) | deploy/, scripts/, docs/ | - | DRAFT |
| S132 | 01-22 (Fri) | Accessibility sweep (carried from December DRAFT S90): everything shipped since the S19 pass — palette, ratings, settings, search UI, ServePanel, RunExplainer — focus order, aria-pressed live regions, reduced-motion on `.cmdk-*` | frontend/ | - | DRAFT |
| S133 | 01-26 (Tue) | **v0.2.0 GA gate** (carried from December DRAFT S92; board re-synced 15→18→19→20→21 across S108/S111/S114/S116 — the gate's input now matches the board): 21/21 rows ticked-or-waived → cut `v0.2.0` tag + `docs/RELEASE-v0.2.0.md` (verification table: who verified what when); otherwise an rc+1 triage row listing the blocking findings and their fix plans | repo, docs/ | • | DRAFT |
| S134 | 01-29 (Fri) | Month close: January retro, February draft, CHANGELOG sync, ROADMAP checkbox hygiene for whatever shipped (partial S93 carry-in) | repo, docs/ | - | DRAFT |
| S135 | 01-02 (Sat) | GITHUB-ISSUES re-reconcile (S57 class): the issue index the GA gate reads was last reconciled 2026-11-14 and the train shipped past it — #38 (in-app guides) still OPEN five weeks after S102's `/guides`, #33 still said "LLM stays backlog by choice" after S96's Ask AI + S112's History explainer, #37 still said "Swagger UI theming not started" after S100/S101, #16 still RESOLVED while its screenshot half is Mac debt S118 itself marked HALF LANDED, test census 176 vs 382, #19's "until December is armed" falsified by a closed December + opened January, summary's "#6 has no board recipe yet" falsified by S63 (board #11) — SELF-DRAFTED per rule 3 (no armed TODO row: S127–S134 all DRAFT awaiting GO and not burned early, S63 precedent; January calendar exhausted for the lane) — same drift class as S117–S121/S124; S121 had left this file to S93 DRAFT, but GO hasn't armed anything and the index is a GA-gate input (S133) — partial-intake precedent (S121) rather than letting the gate inherit a stale index | docs/ | - | DONE 2027-01-02 (lane run) — **`docs/GITHUB-ISSUES.md` only; zero code, zero upstream writes (no issue token — flips stay owed, per Bookkeeping).** Every flip read back off the tree/ledger at write time (S117 standard). **(1) Row flips:** #38 OPEN→**RESOLVED** (S102 `/guides` handbook; `frontend/src/pages/Guides.tsx` on disk, S102 row cites the nine sections); #33 RESOLVED-(rule-map-only)→**RESOLVED both phases** (S29 map + S96 Ask AI — `RunExplainer.tsx` "Ask AI"/"Re-ask AI" paths grepped — + S112 History placement); #37 note rewritten — Swagger/ReDoc theming DONE (S100 `docs_theme.py` dark/light bases confirmed in `backend/core/`), motif PART LANDED, only the cartoony-logo design pass remains → stays PARTIAL honestly; #16 RESOLVED→**PARTIAL** (README half fully shipped at S118; screenshots = Mac-session debt, S87 DRAFT/S127 kit — removed from the flip list so Carlos never closes an issue whose half waits on a Mac); #39 gains the S103 trainable-catalog citation (`backend/training/models.py` 3-family catalog confirmed); #12 census 176→**382** (~44–48 s); #18/#19 updated to the closed-December/opened-January reality incl. the honest no-commit-days census from the roll-up; #21 +S101; #22 names the S90→S132 full-sweep DRAFT carry; #25 gains ROADMAP's PRACTICALLY DECIDED, FORMALLY UNSIGNED line (S121); #26/#28/#29/#30/#46 cite the S70/S104–S105/S110–S115/S122 chain and the board rows that now pin them. **(2) Date integrity:** every cited slice date re-grepped off `COMMIT-TRAIN-DECEMBER.md` at write time (S96=12-02, S102=12-08, S103=12-09, S112=12-18 — two first-draft cites caught and corrected in-run). **(3) Bookkeeping re-cut:** flip loop 23 issues, list corrected (+38 −16); **live `api.github.com` re-check run this morning — still exactly #18/#20/#24/#27 closed upstream, no S57-era flip was ever executed**; summary tallies re-counted (closed 4 / signed-off 2 / flip-pending 23 / Mac-pending 8 on board #1–#8+#11 / genuinely open 9), the stale "#6 has no board recipe" note retired, priority footer re-pointed from the November ledger to this one. Deliberately NOT taken: no DRAFT row burned early (S127/S132/S133 cross-referenced only); no upstream GitHub writes; November/December ledger rows verbatim. Verification: suite **382 passed** (`backend/.venv-smoke/bin/python -m pytest tests -q`, 47.28 s) before the edits — docs-only diff re-verified **382 passed** after; no `frontend/`/`backend/` files in the diff so the tsc/vite gates are moot; all `docs/…` paths cited in the new text confirmed to exist. Ops receipt (the S123/S124 follow-through): the **4th consecutive scheduled backup landed** — `backup.log` gained `backup_db: ok …llmtuner-app-20270102-120002.db (3584000 bytes, integrity ok, keeping newest 14)`, fired 04:00 PT = 12:00 UTC, filename's own `date -u` stamp proving the S124 timezone relabel holds a 4th day. No MAC bullet (index-only row; board stays 21-wide, no sync owed — the S117 rule). DONE |

## Explicitly deferred / not scheduled (unchanged from December)

- Password-reset-by-email (needs an SMTP decision + secrets; per ADR-001 stays out).
- The two spike platforms (React Native / native macOS, board rows 9–10) —
  recipes exist, no lane work until issue #25 picks a direction.
- Advanced training mode / hyperparameter surface (ROADMAP parking lot).
- The full `docs/RETRO-2026.md` annual retro — S95's remit, GO's to arm (the
  roll-up above is deliberately numbers-only, not the retro).

## Standing lane rules (unchanged)

1. One visible commit minimum per run; zero-push = run failure.
2. Oldest-first TODO burns; catch-up cap 3 rows/run; today's row reserved
   for hotfixes. DRAFT rows are never burned early (S63 precedent) — only
   cross-reference fixes may touch them.
3. Exhausted calendar → self-draft from ROADMAP + MAC-VERIFY debt (rule 3
   keeps the streak, never scope-creeps); the burned row lands in THIS file.
4. Verify before commit: `backend/.venv-smoke/bin/python -m pytest tests -q`
   all green; `tsc --noEmit` + `npm run build` whenever `frontend/` is touched.
5. Every new router gets at least one assertion against the REAL `main.app`
   (S74 lesson — fixture-mounted tests hide mount bugs).
