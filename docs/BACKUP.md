# BACKUP — :8090 app database (S46)

One-command online backup + rotation for the live SQLite DB, plus a tested
restore drill. Script: `scripts/backup_db.sh` (repo), snapshots under
`~/.llmtuner/backups/` (outside the repo — never commit these).

## What gets backed up

`~/.llmtuner/app.db` — users, datasets, QA pairs, training runs + persisted
error text, fine-tuned model metadata, chat sessions, bridge permissions,
device artifact pointers, alembic version. The snapshot uses SQLite's online
backup API (the same mechanism as `sqlite3 .backup`), so it is consistent even
while the backend is writing. No server stop, no `-wal` games.

## Manual run

```bash
bash /home/hermes/llm-fine-tuner-agent-tester/scripts/backup_db.sh
# expected: backup_db: ok /home/hermes/.llmtuner/backups/llmtuner-app-<UTC stamp>.db (NNN bytes, integrity ok, keeping newest 14)
```

Tunables via env: `LLMTUNER_DB`, `LLMTUNER_BACKUP_DIR`, `LLMTUNER_BACKUP_KEEP`
(default 14), `LLMTUNER_PY`. The script integrity-checks every snapshot
(`PRAGMA integrity_check`) and only then rotates.

## Cron (installed 2026-12-29 — honest history, schedule truth-synced 2026-12-30 S124)

Daily **04:00 box-local (America/Los_Angeles, 04:00 PT)** — i.e. `0 4 * * *`
fires in the crontab's timezone, which on this box is PT, not UTC. Flock-
guarded like the keepalive line, logged:

```
0 4 * * * /usr/bin/flock -n /tmp/llmtuner-backup.lock bash /home/hermes/llm-fine-tuner-agent-tester/scripts/backup_db.sh >> /home/hermes/.llmtuner/backups/backup.log 2>&1
```

**This section lied for 53 days.** S46 (2026-11-06) wrote "Cron (installed)"
with this exact line, but the line was NEVER placed into `crontab -l` on the
VPS: the S123 lane run found zero backup entries in the crontab and the
directory's only snapshot was `llmtuner-app-20261106-175833.db` — the
November drill's manual run. `backup.log` did not exist because nothing ever
scheduled the script. The docs-only claim survived S46's write, S69/S74 ops
touches and S120's ops-reality rewrite because nobody re-ran `crontab -l` —
the same class as S122's stale-build drift (a doc asserting a fact about the
box that the box does not hold). Line installed verbatim 2026-12-29 14:06 UTC
Line installed verbatim 2026-12-29 14:06 UTC (06:06 PT) and confirmed in `crontab -l`.

**First scheduled run: PROVEN 2026-12-30 (S124) — and it exposed one more
box fact this section had wrong.** Ubuntu's cron (`3.0pl1`, no per-entry
`CRON_TZ` support) fires `0 4 * * *` in **crontab-local time**, and this box
is `America/Los_Angeles`: the run landed at **04:00 PT = 12:00 UTC**, not the
"04:00 UTC" this doc asserted. The receipt itself is the evidence —
`backup_db.sh` stamps snapshot names with `date -u`, so the first scheduled
file is `llmtuner-app-20261230-120002.db` (12:00 UTC = 04:00 PT), mtime
Dec 30 04:00 local, with the expected line appended to `backup.log`:

```
backup_db: ok /home/hermes/.llmtuner/backups/llmtuner-app-20261230-120002.db (3584000 bytes, integrity ok, keeping newest 14)
```

Forensics on that snapshot (same run): `PRAGMA integrity_check` → `ok`;
alembic `e5a9c3d7b481` == live head — the Nov-6 downgrade trap S123 named
is gone, this IS a restore-current schema; all 9 tables' row counts match
live exactly (users 4, datasets 7, qa_pairs 1052, training_runs 1,
fine_tuned_models 0, chat_sessions 0, chat_messages 0, bridge_permissions 0,
device_artifacts 0).

The schedule was **left at 04:00 PT on purpose**: that is the genuinely
quiet hour on a PT-clocked box, the operator lives on PT time, and pinning
"true 04:00 UTC" instead would make the local firing wobble ±1 h with DST.
The receipts are already UTC-stamped by the script, which is where UTC
actually matters. Lesson recorded with the drift class: **a cron line
written next to a "UTC" label only runs at UTC if the box's timezone is
UTC — check `readlink /etc/localtime` before ever claiming an hour.**

Verify with `crontab -l | grep backup_db` (must show the line) and
`tail ~/.llmtuner/backups/backup.log` (one ok line per day, appended).

## Restore drill (tested 2026-11-06 UTC, RE-RUN 2026-12-29 S123)

**Caveat that the November drill could not anticipate (S123):** the newest
file in the dir is not automatically the right restore target. The
2026-11-06 snapshot sits on alembic `f2c9d8e4a715` — it predates the S58
rating, S67 FTS mirror (6 triggers + `*_fts` tables) and S75
`chat_messages.status` migrations. Restoring it onto the live path today
would boot the app against a schema three revisions behind. Before any real
restore, compare the snapshot's `alembic_version` with the head in
`backend/alembic/versions/` (currently `e5a9c3d7b481`); a behind-head
snapshot is archive-forever, restore-never (or restore + `alembic upgrade
head` with Carlos watching).

Procedure:

1. Pick the newest snapshot: `ls -1t ~/.llmtuner/backups/llmtuner-app-*.db | head -1` — **then check its revision** (S123): `sqlite3 <snap> 'SELECT version_num FROM alembic_version'` must equal the head in `backend/alembic/versions/`; a behind-head snapshot goes to step 3 only with an `alembic upgrade head` plan.
2. Stop the backend (Ctrl-C the process keepalive supervises, or let the restart below do it) and restore to a **scratch copy first**: `cp <snapshot> /tmp/restore-check.db`, then `PRAGMA integrity_check` and row-count spot checks before touching the live file.
3. Real restore: stop the :8090 backend (the restart runbook in
   `docs/PUBLIC-INSTANCE.md` names the process), `cp <snapshot>
   ~/.llmtuner/app.db` (default path is `$LLMTUNER_HOME/app.db`, overridable
   via `LLMTUNER_DB`), then start it again — keepalive also probes `/health`.
4. Verify: `curl -s http://127.0.0.1:8090/health` → `{"status":"ok"}`; log in; check the Datasets list.

Drill actually executed on 2026-11-06: snapshot
`llmtuner-app-20261106-175833.db` (2,641,920 bytes) → file-level restore to a
scratch path → `PRAGMA integrity_check` = ok → row counts matched the live DB
exactly (users 4, datasets 7, qa_pairs 1052, training_runs 1, others 0,
alembic_version 1). Rotation logic verified separately (KEEP=2, three runs →
newest two kept). Live DB was never overwritten during the drill.

Drill RE-RUN 2026-12-29 (S123), against a snapshot made minutes earlier by
the script itself: `bash scripts/backup_db.sh` → `backup_db: ok
/home/hermes/.llmtuner/backups/llmtuner-app-20261229-140529.db (3584000
bytes, integrity ok, keeping newest 14)` — first real snapshot in 53 days,
taken live (backend serving, no stop), chmod 600. Scratch restore
(`cp` → `/tmp/restore-check-20261229.db`) then, vs the live DB:
`PRAGMA integrity_check` = ok; `alembic_version` = `e5a9c3d7b481` = live head
(November's snapshot fails this check — see caveat above); table inventory
identical incl. all ten `*_fts` mirror tables; FTS trigger count 6 = 6;
every user table row count matches (users 4, datasets 7, qa_pairs 1052,
training_runs 1, all FTS shards equal); full-row sha256 over `users`
(ordered by id) identical live vs snapshot — content equality, not just
count equality. Live DB never touched; scratch file removed after.

## Security

- Snapshots are chmod 600, dir 700 (umask 077). They contain user rows and
  account metadata — treat them like secrets. Never commit them, never copy
  them into the repo tree.
- Optional off-box copy (run from wherever the destination key lives):
  `scp ~/.llmtuner/backups/llmtuner-app-*.db carlos@elsewhere:llmtuner-backups/`

## Scope note

The row's `deploy/` path is still root-owned on the VPS; the lane could not
place anything there (pending Carlos's one-time
`sudo chown -R hermes:hermes deploy/`). Everything this slice needs therefore
lives in `scripts/` + `docs/` — the docs-only fallback the row explicitly
allows.
