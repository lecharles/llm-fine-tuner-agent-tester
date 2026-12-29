# MAC-VERIFY — the 21 pending Mac verification slices

S45 retro logged "10-slice Mac verify debt"; the board has since absorbed
five more pending slices (S49, S50 — DONE with Mac-verify recipes in the
November ledger — plus the S2 `llmtuner app` recipe this S63 checkpoint adds,
the S62 `serve` lane, and the S73 docs-v3 walkthrough — run DEMO v3
Scripts A–C verbatim on the Mac and file any doc/behavior divergence),
row 16 was added at the S74 month close (v0.2.0-rc surfaces check —
rides the same Mac session, ~2 minutes), and S108 synced the last two
drift catches: **rows 17–18 (S103 model families, S107 prune the shelf)**
shipped December slices whose numbered Mac recipes lived ONLY in their
ledger rows — the exact staleness class S63 was invented to kill. S111
synced the class again: **row 19 (S110 — the bridge, with memory)** was
burned as a takeover whose 7 numbered recipes lived only in the December
ledger. S114 syncs it once more: **row 20 (S113 — the fuse + serve
handoffs)** burned as a takeover whose 7 numbered recipes lived only in
the December ledger. S116 syncs the class a fifth time: **row 21
(S115 — the fuse paper trail)** burned 12-21 with a • Mac bullet whose
6 numbered recipes (fuse-attempts.log happy path, failure-without-a-fake,
mlx-reason capture, rotation bound, torn-run honesty) lived only in the
December ledger.
Every slice below is marked **DONE (Mac verify
pending)** (or `CODED — AWAIT MAC VERIFY`) in the ledger — code shipped and
VPS-verified, but the Apple-Silicon half has never been run. This doc turns
each pending recipe into an exact checklist. Tick the date column (or reply
with the step that diverged) and the lane flips the slice to plain DONE.

Recipe sources are the original commit bodies — commands reproduced verbatim
where possible; `git log --grep <slice>` for full context.

> **2026-12-28 (S122):** the VPS-provable halves of rows 15/16/18/19/20 are
> burned WITH RECEIPTS below (§ VPS halves) — and the box itself needed the
> S55 runbook: it had been serving a Dec 11 build (S113 doors 404). Mac
> halves all still pending; no row is tickable from this alone.

## Verification board

| # | Slice | What it proves | Source commit | Verified (date) |
|---|-------|----------------|---------------|-----------------|
| 1 | S5 — icon pipeline | `make_app_icon.sh` renders llama icon → `.icns` on macOS | `e0070ea` | ☐ |
| 2 | S6 — app bundle | `LLM Tuner.app` double-click: Dock identity + floating window | `2eb9b32` | ☐ |
| 3 | S7 — menu-bar extra | `llmtuner menubar` (rumps) status dot + controls | `2eb9b32` (S5/S6/S7 chain) | ☐ |
| 4 | S16 — v0.1.0 E2E | tag checkout → doctor → `up` → DEMO Script A end-to-end | `0d2a2a5` | ☐ |
| 5 | S23 — macOS installer | curl \| bash runtime install + `.command` double-click + idempotency | `01d66cf` | ☐ |
| 6 | S24 — companion | `companion.py --self-test` PASS on real darwin/arm64 + live pairing | `aa749ac` | ☐ |
| 7 | S25 — opt-in bridge | consent prompt → scoped grant → bridge online → real-data job ok:true | `f42a8de` | ☐ |
| 8 | S26 — data split | device artifact pointer ledger: artifacts stay local, hosted shows metadata | `5ae26cf` | ☐ |
| 9 | S42 — React Native spike | Expo WebView shell loads :8090 with ATS exception | `c81bf5b` | ☐ |
| 10 | S43 — Swift spike | swiftc menu-bar snippet + Process self-test + Keychain CLI check | `fb7579e` | ☐ |
| 11 | S2 — floating app window | `llmtuner app`: Chrome `--app` frameless window + default-browser fallback | `2eb9b32` era (Sept) | ☐ |
| 12 | S49 — companion pairing | Bridge-page token → `llmtuner companion --pair` redeem → online badge → revoke kills it | S49 (`docs/COMMIT-TRAIN-NOVEMBER.md` row) | ☐ |
| 13 | S50 — Mac train handoff | "Train on this Mac" → WS job → loss stream back → kill/revoke failure paths | S50 (row) | ☐ |
| 14 | S62 — `llmtuner serve` | Modelfile gen + offline smoke → real `ollama create` + `ollama list` confirm | S62 (row) | ☐ |
| 15 | S73 — docs v3 walkthrough | DEMO v3 Scripts A–C verbatim (seed, ratings, serve confirm, bridge handoff, palette) — doc claims must match the running app | S73 (row) | ☐ |
| 16 | S74 — v0.2.0-rc surfaces | version lockstep on the Mac install + `llmtuner --version` + search live on the VPS half of Script C (palette must now return results, not 404) | S74 (row) | ☐ |
| 17 | S103 — model families | Train page 7-row catalog beyond Llama: Qwen2.5 + Gemma 3 train → fuse (bf16 twin) → compare fan-out + catalog gate negative | S103 (`docs/COMMIT-TRAIN-DECEMBER.md` row) | ☐ |
| 18 | S107 — prune the shelf | DELETE cascade on real Mac artifacts: run prune REMOVES `backend/_training_runs/<id>/`, model prune keeps the history row, compare ✕ resets the live view | S107 (row) | ☐ |
| 19 | S110 — the bridge, with memory | Companion actually SENDS the S26 artifacts report (connect + after train/fuse); Bridge page reads S50's job history (live loss replay) + the pointer ledger, Forget re-upserts on reconnect | S110 (`docs/COMMIT-TRAIN-DECEMBER.md` row) | ☐ |
| 20 | S113 — the fuse + serve handoffs | The two dead bridge scopes finally dispatch from the web: Fuse on this Mac on a finished train card + on the adapter ledger row (durable door), Pull into Ollama on serve-granted cards; consent gates + tag validator never dispatch a rejected frame | S113 (`docs/COMMIT-TRAIN-DECEMBER.md` row) | ☐ |
| 21 | S115 — the fuse paper trail | Every dispatched fuse attempt leaves a bounded `fuse-attempts.log` (outcome · timestamp · pid · rc · clipped streams, one-generation rotation); failed jobs show the real `fuse.log` tail + the record path in the web card — the evidence half of issue #46 | S115 (`docs/COMMIT-TRAIN-DECEMBER.md` row) | ☐ |

Also carry over from S45 (`2697a48`): `git tag --list 'v0.1*'` shows v0.1.0 +
v0.1.1, and `v0.1.1` resolves to the month-close commit. Fold into #4 below.

## VPS halves — burned 2026-12-28 (S122, lane VPS box, no Mac needed)

Several board rows carry a "provable at :8090 without the Mac" half buried
in their tails. Today the lane ran every one of them against the live
instance and they FAILED FIRST — the box was serving a Dec 11 build
(S113's fuse/serve doors and S107's prune DELETEs were not in its openapi
at all: rows 18/20's VPS halves were literally 404). After the S122 restart
per the `docs/PUBLIC-INSTANCE.md` runbook (openapi 52→54 paths; full record
in that doc's restart record), all VPS halves are green with receipts:

```bash
# all run unauthenticated from the VPS against http://127.0.0.1:8090
curl -s -o /dev/null -w '%{http_code}\n' 'http://76.13.122.86:8090/api/search?q=receipt'
# 401   — row 15 §1 tail + row 16 step 3: search router mounted + guarded (NOT the pre-S74 404)
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8090/api/bridge/permissions/1/fuse
# 401   — row 20's VPS half: the fuse door is live + guarded (was 404 = stale build, since fixed)
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8090/api/bridge/permissions/1/serve
# 401   — row 20's serve door, same proof
curl -s -o /dev/null -w '%{http_code}\n' -X DELETE http://127.0.0.1:8090/api/training-runs/999999
curl -s -o /dev/null -w '%{http_code}\n' -X DELETE http://127.0.0.1:8090/api/fine-tuned-models/999999
curl -s -o /dev/null -w '%{http_code}\n' -X DELETE http://127.0.0.1:8090/api/chat-sessions/999999
# 401   — row 18's VPS half: all three prune doors mounted + guarded
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8090/api/bridge/artifacts
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8090/api/bridge/jobs
# 401   — row 19's VPS half: the two bridge-memory readers are live
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8090/api/auth/export
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8090/api/training-runs/models
# 401   — S104/S103 surfaces guarded as designed
```

Structural proofs from the live schema (`GET /openapi.json`, 200):
version `0.2.0`, **54 paths** (was 52 on the stale build);
`/api/bridge/permissions/{permission_id}/fuse` and `/serve` carry POST;
`/api/training-runs/{run_id}`, `/api/fine-tuned-models/{model_id}` and
`/api/chat-sessions/{session_id}` carry DELETE. CSP baseline re-verified
after the restart: header on `/` and on an `/api/*` 404, absent on `/docs`;
`/health` `{"status":"ok"}`; `/api/bridge/pair` 422 on a malformed body;
`/welcome` + deep-link fallback 200 text/html; `/redoc` 200; frontend
`dist/` confirmed current (built at S117, Dec 23, nothing in `frontend/src`
newer — the served asset hashes match `dist/assets/`).

What this BURNS and what it does NOT: the 401-vs-404 mounts, the openapi
census, the CSP/router health checks, and the stale-build precondition are
settled with dates — rows 15/16/18/19/20/21 keep their ☐ because their
**Mac halves are untouched**: real pairing, real train/fuse/serve jobs,
`fuse-attempts.log` contents, ledger-vs-disk truth, artifact reports and the
`ollama list` confirms still need the Apple-Silicon session. Rows 1–14 and
17 were already 100% Mac-side; nothing changed for them except row 20's
"expect 401 not 404" first step is now true on the deployed box. Carlos:
when you tick a row, its VPS half no longer needs re-checking — point your
notes straight at the Mac steps.

---

## 1. S5 — icon pipeline (`e0070ea`)

```bash
cd ~/llm-fine-tuner-agent-tester && git pull --ff-only
./scripts/make_app_icon.sh
```
Expect: `ok: <repo>/build/AppIcon.icns (NNNNN bytes, from .../favicon.svg)`
```bash
ls build/appicon.iconset
sips -g pixelWidth -g pixelHeight build/appicon.iconset/icon_512x512@2x.png
```
Expect: 10 PNGs (16/32/128/256/512 + @2x); @2x measures 1024×1024, llama glyph
on dark rounded square. Open `build/AppIcon.icns` in Preview — crisp at 16px
and 1024px zoom. Re-run the script once more: identical `ok:` line (idempotent).

## 2. S6 — LLM Tuner.app bundle (`2eb9b32`)

Do #1 first, then:
```bash
PYTHONPATH=cli python3 -m llmtuner bundle
```
Expect: `📦 Built LLM Tuner.app at ~/Applications/LLM Tuner.app` with
`icon: .../Resources/AppIcon.icns`.
```bash
open ~/Applications/"LLM Tuner.app"
```
Expect: Terminal starts the local backend on :8000; within ~20s a floating
tabless LLM Tuner window appears. Dock + app menu say "LLM Tuner" with the
llama icon (note here if Chrome's menu name leaks instead). Re-open while the
backend already runs → **no** second Terminal. Re-run the bundle command →
clean overwrite, no errors.

## 3. S7 — menu-bar extra (`llmtuner menubar`, rumps)

```bash
PYTHONPATH=cli python3 -m llmtuner menubar
```
Expect: llama status dot in the menu bar; menu offers open window, start/stop,
quit; dot flips with backend state. Quit via the menu — no orphaned process
(`pgrep -f menubar` empty after). If rumps is missing, install with
`python -m pip install rumps` (it is the documented optional dep).

## 4. S16 — v0.1.0 E2E (`0d2a2a5`)

```bash
git pull --ff-only && git fetch --tags
git tag --list 'v0.1*'                  # Expect: v0.1.0 and v0.1.1
git checkout v0.1.0 && git describe --tags   # Expect: v0.1.0
PYTHONPATH=cli python3 -m llmtuner --version # Expect: "llmtuner 0.1.0"
PYTHONPATH=cli python3 -m llmtuner doctor    # Expect: Apple Silicon + mlx-lm ok
PYTHONPATH=cli python3 -m llmtuner up --port 8000
```
Open `http://localhost:8000/docs` → header "LLM Fine Tuner & Agent Tester
API — version 0.1.0"; `/openapi.json` shows `"version": "0.1.0"`. Then run
`docs/DEMO.md` **Script A** end-to-end (~20 min): /welcome → signup →
generate 10 pairs (Ollama badges) → import demo-refunds.csv → train 10–20
iters (live loss curve; a dead run shows the red error box) → compare 5
columns; tuned answer cites 30-day+receipt; every answer ≤ ~150 words.
`git checkout main` when done.

## 5. S23 — macOS installer (`01d66cf`)

```bash
bash -n install/macos.sh && bash -n install/macos-installer.command  # prints nothing
curl -fsSL https://raw.githubusercontent.com/lecharles/llm-fine-tuner-agent-tester/main/install/macos.sh | bash
```
Expect: green ✅ per stage, ending "Local runtime installed at ~/.llmtuner" +
doctor output. In a **new** Terminal tab: `llmtuner doctor` then `llmtuner up`
→ http://localhost:8000 serves the web shell. One-file path: Finder →
right-click `install/macos-installer.command` → Open → Open (Gatekeeper blocks
plain double-click first run). Idempotency: re-run the curl pipeline →
"Updating existing install", no errors. Skip flag:
`LLMTUNER_SKIP_OLLAMA=1 bash install/macos.sh` → notice it skipped Ollama.
Optional: 20-iter run on the demo dataset, queued → running → completed.
Findings on #26; flips to DONE after pass.

## 6. S24 — local companion self-test (`aa749ac`)

```bash
cd ~/.llmtuner && git pull origin main && source .venv/bin/activate
python -m pip install -r companion/requirements.txt   # "Successfully installed websockets-1x"
python companion/companion.py --self-test
```
Expect: `[companion] paired as companion test-c1 on darwin/arm64 mlx=True
ollama=True` then `SELF-TEST PASS — ...`; `echo $?` → 0. If mlx/ollama flags
are False, run `llmtuner doctor` and fix first. Live half (pairing against a
running backend, job frames) now rides #12 (S49) and #13 (S50) — those have
shipped; run this self-test first, then #12/#13 with a real grant.

## 7. S25 — opt-in bridge (`f42a8de`)

On the Mac, repo: `git pull origin main`. In the hosted web app (:8090), open
the Bridge consent sheet → name the device (e.g. `studio-mac`), keep default
scopes → **Copy** the token, paste and run the shown companion command in the
Mac terminal. Expect: within ~2s the Bridge row turns online/green with the
Mac capability snapshot; submit a small job (status or train probe) → payload
with real Mac data, `ok:true`. Then revoke in the UI and confirm the WS drops
(terminal exits with auth error = terminal, exit code 2). Full steps in
`git show f42a8de` body; divergence → #28.

## 8. S26 — device/hosted data split (`5ae26cf`)

Prereq: #7 passed (grant exists). With the team instance env, create/update a
Bridge grant, let the companion sync, then on the hosted side:
`GET /api/bridge/artifacts` → Expect: one row per device artifact (kind
adapter, `device_name: studio-mac`) — metadata only, no weights uploaded;
`DELETE` removes the pointer, file stays on the Mac. Spot-check the local
half: `llmtuner` train/export/serve still find adapter + fused dirs on the
Mac exactly as before. Full probe script in `git show 5ae26cf` body;
findings → #29.

## 9. S42 — React Native shell spike (`c81bf5b`)

Per `docs/SPIKE-REACT-NATIVE.md` (recommendation A: Expo WebView,
private-TestFlight first):
```bash
npx create-expo-app@latest lt-shell && cd lt-shell && npx expo install react-native-webview
```
Replace `App.js` with the shell from the commit body (`SHELL_URL =
http://76.13.122.86:8090`), add the ATS `NSAllowsArbitraryLoads` exception per
the doc, then `npx expo start` on a real iPhone (dev build).
Expect: :8090 login screen renders in the WebView; sign in; loss curve polls.
Record the three gating conditions from the spike (TLS, ATS waiver, session
storage) as pass/fail. Findings on #25.

## 10. S43 — Swift menu-bar spike (`fb7579e`)

Per `docs/SPIKE-NATIVE-MACOS.md` §Verification, three numbered checks:
```bash
# 1. compile the menu-bar snippet from the doc
swiftc /tmp/lt-menubar.swift -o /tmp/lt-menubar && /tmp/lt-menubar   # Expect: status item appears
# 2. Process self-test: spawn the Python companion from Swift and read exit code
#    (snippet in doc §Verification) — Expect: exit 0, hello/welcome frame logged
# 3. Keychain CLI check for pairing-token storage:
security add-generic-password -s llmtuner-pair -a carlos -w testtoken && \
  security find-generic-password -s llmtuner-pair -g; security delete-generic-password -s llmtuner-pair
```
Expect: item 2 proves option A (thin Swift shell over the S24 companion) is
viable before any Gatekeeper/Developer-ID decision. Findings on #25.

## 11. S2 — floating app window (`llmtuner app`)

Added by the S63 checkpoint — this was the one Mac-await slice from the
October board with no recipe (flagged in `docs/GITHUB-ISSUES.md` #6).

```bash
cd ~/llm-fine-tuner-agent-tester && git pull --ff-only
PYTHONPATH=cli python3 -m llmtuner up --port 8000        # tab 1: local backend
PYTHONPATH=cli python3 -m llmtuner app --size 1200x800 --position 100x100 --fresh
```
Expect (in order): if the backend tab isn't up yet, the cheap reachability
warning `⚠️  Nothing answering on :8000 — start it with ...` and the window
opening anyway; then `🪟 Opening http://localhost:8000 in app window
(Google Chrome, 1200x800 @ 100,100)` and a **frameless, tabless** Chrome-app
window at that exact geometry showing the web shell. `--fresh` isolates the
profile (`~/.llmtuner/app-profile`) so a normal Chrome session already
running doesn't swallow the window — re-run without `--fresh` while Chrome
is open and check the window still appears (it may focus into the existing
session instead — note which happened). Quit the app window, then kill
Chrome entirely and test the fallback path: `mv`/quit Chrome, Edge, Chromium
and Brave so none is in `/Applications`, re-run — Expect
`🌐 No Chrome-family browser found — opening http://localhost:8000 in the
default browser.` and Safari opening the shell. Findings → issue #6.

## 12. S49 — companion pairing (`docs/COMMIT-TRAIN-NOVEMBER.md` S49 row)

Recipes verbatim from the ledger row:
```bash
cd ~/llm-fine-tuner-agent-tester && git pull --ff-only
python -m pip install -r companion/requirements.txt
```
Bridge page → grant a peer (e.g. `air-m1`) with `status`+`train` → copy the
token, then:
```bash
PYTHONPATH=cli python3 -m llmtuner companion --pair --hub https://<host>
```
Paste the token at the hidden prompt → Expect `✅ Paired "air-m1"` and a
0600 `~/.llmtuner/pair.json` (`ls -l` to confirm; the token must NOT appear
in `ps aux | grep llmtuner` — paste beats argv). Then `PYTHONPATH=cli
python3 -m llmtuner companion` → within one 15 s heartbeat the Bridge row
flips to a `paired` online badge; run Probe → capabilities row renders.
`python -m llmtuner companion --status` → pairing shown with token masked
(tail-only). Revoke in the UI → Expect the live socket dies on the spot;
re-running the companion must fail the paste pre-flight with the one-shot
401 wording. Findings → issue #28 chain.

## 13. S50 — Mac train handoff (`docs/COMMIT-TRAIN-NOVEMBER.md` S50 row)

Prereq: #12 passed, and the Bridge grant includes `train`. On the Mac pull +
`pip install -r companion/requirements.txt`, re-pair if the grant changed.
Web → dataset → **"Train on this Mac"** button → job card shows
`queued → running` and loss points stream in (S50 caps the stream at 80
points so the 1 MiB WS frame limit is never hit). Failure halves: **(a)**
kill the companion mid-job → job flips to failed with detail, and any second
pending job on that peer flips too; **(b)** revoke the peer while a job is
queued → live socket dies, queued jobs fail on the spot. `GET
/api/bridge/jobs` (owner JWT) mirrors what the card shows. Findings → #28.

## 14. S62 — `llmtuner serve` (`docs/COMMIT-TRAIN-NOVEMBER.md` S62 row)

From the repo checkout (needs a real fused dir with a GGUF — after §4 of
`docs/RESEARCH_MLX.md` converts one, or `--path` to any .gguf):
```bash
PYTHONPATH=cli python3 -m llmtuner serve --latest
```
Expect `📝 Modelfile → …/_training_runs/<N>/fused_model/Modelfile`,
`FROM …-f16.gguf`, `✅ Offline import smoke passed`, the next-step line,
exit 0. A safetensors-only fused dir must print the `convert_hf_to_gguf.py`
hint, exit 1, and write NO Modelfile. Then the real import:
```bash
PYTHONPATH=cli python3 -m llmtuner serve --path <fused-dir> --quantize q4_K_M --create
ollama list          # Expect the ft-… tag present
ollama run ft-<tag> "hello"
```
Expect `🏗️ Creating ft-… (QUANTIZE Q4_K_M rides the Modelfile)...` then
`✅ Import smoke confirmed`. Hosted half: `GET
/api/fine-tuned-models/{id}/modelfile` with a JWT → `has_gguf:true` + the
tag + create_command (owner-only, even for public rows; a stranger's token
must 404). Findings feed the S70 checkpoint.

## 15. S73 — docs v3 walkthrough (`docs/COMMIT-TRAIN-NOVEMBER.md` S73 row)

This is a docs slice: the recipe proves QUICKSTART/DEMO v3 describe the
*running* app. Pull current `main` on the Mac, then run
`docs/DEMO.md` **Scripts A → C verbatim** and file every divergence as a
doc bug (the commands, button labels, and expected outputs are assertions):

1. **Script A on the Mac** (`git pull --ff-only`, `llmtuner up`):
   - Signup/local first run → **Datasets must already list the 10-pair
     starter demo with the `demo` badge** (S71 seed) and Welcome must show
     the "Run the starter demo" CTA with the 10–20 / 200–400 ladder.
   - Train 10–20 iters → loss card has axis labels + hover tooltips
     (`iter N · loss 0.0000`, S51); starting a **second run while one is
     active must be refused** with the blocking run named (S59).
   - `PYTHONPATH=cli python3 -m llmtuner serve --latest --create` →
     `✅` + tag confirmed against real `ollama list` (S70 parse; a false
     "not in `ollama list`" after a successful create = S62 regression).
   - Compare → 👍/👎 a reply, **reload the page**: thumbs + session
     leaderboard persist (S58); a dead column keeps its ⚠ row after
     reload (S75).
   - **⌘K** → type `receipt` → datasets/pairs sections with highlighted
     snippets (S67/S68). The router-mount bug S73 caught was fixed in S74
     and the VPS restarted at close — on the VPS URL the palette must now
     return results (a 404-empty result here is a REGRESSION, re-file).
2. **Script C** (needs the VPS up + #12/#13 recipes' grant): pair
   `air-m1` with `status`+`train`, run "Train on this Mac" from the
   hosted shell, watch loss stream into the web job card, kill/revoke
   halves as written. The doc's claim that **no dataset pre-sync is
   needed** (pairs ride the job, written locally as `bridge` source) is
   part of what you're verifying.
3. Re-shoot the new authenticated shots listed in `docs/SCREENSHOTS.md`
   (pairing sheet, Mac-job card, Settings, palette — mount fix shipped
   S74, so the palette subjects are shootable) if
   the walkthrough passed — 1440×900, `Cmd+Shift+4` + `Space`.
Expect: zero divergence between doc and app. Any step that reads wrong →
note it in the ledger row and the lane fixes the doc (doc bug) or the
code (product bug, file an issue). Findings → #16 chain + S74 close-out.

## 16. S74 — v0.2.0-rc surfaces (`docs/RELEASE-v0.2.0-rc.md`, ledger S74 row)

Rides #15's session — this is the release-side tick, ~2 minutes.

1. In the Mac checkout after `git pull --ff-only`:
   ```bash
   git tag --list 'v0.2*'          # expect: v0.2.0-rc
   git describe --tags HEAD        # expect: v0.2.0-rc (or -N-g if pulled past it)
   ```
2. Version lockstep on the Mac (all three must print `0.2.0`):
   ```bash
   PYTHONPATH=cli python3 -m llmtuner --version   # expect: llmtuner 0.2.0
   grep '"version"' frontend/package.json          # expect: "version": "0.2.0"
   curl -s http://localhost:8000/openapi.json | python3 -c \
     'import json,sys; print(json.load(sys.stdin)["info"]["version"])'  # expect: 0.2.0
   ```
3. Search live on the hosted half (the S73 mount fix, restarted at close):
   open http://76.13.122.86:8090 → ⌘K → `receipt` → results (NOT the
   pre-S74 404-empty); or `curl -s -o /dev/null -w '%{http_code}\n' \
   http://76.13.122.86:8090/api/search?q=receipt` → **401** (route mounted
   + guarded; a 404 means the fix did not deploy).
4. Walk `docs/RELEASE-v0.2.0-rc.md` "What shipped" — any row whose claim
   you can already disprove on this Mac (e.g. serve confirm, palette, seed
   badge) is a finding; otherwise reply "rc surfaces ok" and the GA gate
   (board 21/21) is purely the remaining recipe ticks.
Expect: 401 (not 404) unauthenticated on `/api/search`, `0.2.0` everywhere,
tag resolves. This row exists because "version lockstep" was only a comment
until S74 made it a test — verifying it on the Mac closes the -rc→GA loop.

## 17. S103 — model families (`docs/COMMIT-TRAIN-DECEMBER.md` S103 row)

Rides the #4/#14 session (needs `llmtuner up` + disk for two small twins —
Qwen2.5 0.5B ≈ 1 GB, Gemma 3 1B ≈ 2 GB). On the Mac, `git pull --ff-only`
and restart so the new backend + catalog serve, then:

1. Train → the Base-model select shows **7 rows** across 3 families
   (`Llama 3.2 1B/3B · Qwen2.5 0.5B/1.5B/3B · Gemma 3 1B/4B`), each row
   carrying params + approx disk; the family note renders under the select.
   A select with only Llama rows means the app predates the catalog.
2. Pick **Qwen2.5 0.5B** + the starter demo (S71 seed) + iters 20 → start →
   the run card shows the Qwen repo, loss falls, fuse/export complete. The
   bf16 twin downloads once — the first Qwen run is slower by that pull
   (expected, not a hang).
3. Compare the fused Qwen → the base column must fan out to the Qwen twin
   (an adapter speaks only to its own base; a broken line-up at the local
   mlx server IS the finding — log it).
4. Same for a **Gemma 3 1B** run; findings for both new families back here.
5. Negative gate on the Mac too:
   ```bash
   curl -s -X POST localhost:8000/api/training-runs \
     -H "Authorization: Bearer $(…local token…)" -H 'Content-Type: application/json' \
     -d '{"dataset_id":1,"base_model":"mlx-community/Nonexistent-9B-4bit"}'
   ```
   Expect `{"detail":"Unknown base model 'mlx-community/Nonexistent-9B-4bit'.
   Pick one from the catalog: …"}` — a 425 here means the app predates the
   catalog (start the fresh build first).

## 18. S107 — prune the shelf (`docs/COMMIT-TRAIN-DECEMBER.md` S107 row)

**Run this row LAST** — it deletes real artifacts, so only after the #14
serve and #15 walkthrough ticks are done with those runs. On the Mac with
local training history:

1. `llmtuner up` → History → hover a **completed** run → 🗑 → the dialog
   must list the fused model record + compare sessions with EXACT counts
   (dry_run preview, S56 discipline) and the line "This machine still
   holds the run's training folder (data, adapters, log) — it is deleted
   with the run."
2. Confirm → check the disk truth:
   ```bash
   ls backend/_training_runs/<id>
   ```
   Expect `No such file or directory` (workspace "removed"). The row
   vanishes from History; the status line reports the transcript counts.
3. Models → 🗑 a model record → the dialog states the run **stays** in
   history and the weights note is present → after Forget the card is gone
   but the History row survives (pruning a record is not pruning its
   provenance).
4. Compare → resume an old session → ✕ on its chip → confirm with message
   count → transcript resets to a fresh setup, the chip disappears, the
   compared models are untouched.
5. Keyboard half (S90 spirit): Tab to a chip → the ✕ becomes visible on
   focus (`:focus-within`), and every destructive button is reachable +
   labelled (`aria-label`) without a mouse.
Expect: cascade counts in dialog == status line after; no orphan
Models/Compare entries pointing at pruned rows; `backend/_training_runs/`
loses only the pruned ids. Findings → this row; VPS half (workspace
"absent") is provable at :8090 without the Mac.

---

## 19. S110 — the bridge, with memory (`docs/COMMIT-TRAIN-DECEMBER.md` S110 row)

Rides the #12→13 chain (pairing + one Mac train) — after #13 you already
have the job and the artifacts this row reads back. **Run it BEFORE #18**
(prune deletes the folders this row inventories). On the Mac:

1. `git pull --ff-only` — no new pip deps (`companion/requirements.txt`
   unchanged). Restart the companion: `llmtuner companion`
   (re-pair per #12 only if the token was revoked).
2. Watch the companion log right after `paired as companion …`:
   expect `reported N artifact pointer(s) (adapter, trainlog, …)` —
   the report-on-connect inventory. If `backend/_training_runs/` holds
   at least one finished run, N > 0.
3. Web Bridge page → **What lives on your Mac**: one card per reported
   pointer — kind badge (adapter/trainlog/gguf/fused), human size, base
   model, `sha 1234567890ab…` ONLY on files ≤ 8 MiB (a big GGUF honestly
   shows no sha — the bytes are never opened, S26 rule), the device path
   in mono, and a device online dot.
4. Train page → **Train on this Mac** (starter demo, 10 iters) → Bridge →
   **Recent Mac jobs**: the job appears `running` (pulse-dot); open the
   card → stage events + the loss curve stream in on the 4 s pulse; on
   finish the badge flips to `completed` with `run #N`.
5. WITHOUT restarting the companion, the ledger gains that run's
   adapter+trainlog rows (the train-complete report fired). If you fuse
   after, a gguf/fused pointer appears too.
6. **Forget pointer** on one row → ConfirmDialog ("Only the pointer is
   erased…") → the row vanishes. Restart the companion → the row comes
   BACK (reconnect inventory re-upsert — a pointer is a report, not the
   truth; the Mac file was never touched).
7. Resilience half: kill the hub connection mid-session (stop the VPS
   process or unplug) — the companion logs at worst
   `artifact report skipped (…)` and reconnects clean; no traceback, no
   lost job.
Expect: `reported N …` line on every connect with work on disk; ledger ==
disk truth after each train; forget+reconnect round-trips; failure modes
degrade to log lines. Findings → this row. VPS half (empty ledger state)
is provable at :8090 without the Mac.

## 20. S113 — the fuse + serve handoffs (`docs/COMMIT-TRAIN-DECEMBER.md` S113 row)

Rides #19's tail (pairing with `fuse` + `serve` scopes + a completed Mac
train give you the device run id the fuse job takes; the pull half needs
the local Ollama from #14's world). **Run it BEFORE #18** — prune deletes
exactly the run folders this row fuses. VPS half first — prove the doors
deployed:

```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST \
  http://76.13.122.86:8090/api/bridge/permissions/1/fuse
```
Expect **401** (route mounted + guarded; a 404 = stale build, restart per
the S55 runbook). Then on the Mac:

1. `git pull --ff-only`, companion untouched — just run
   `llmtuner companion` on a grant carrying `fuse` + `serve`. If the
   grant predates those scopes, dispatching 403s with "re-pair to pick
   up the fresh grant" — re-pair per #12 instead; that wording IS the
   test.
2. Train on this Mac → wait for the done line → the job card now shows
   **Fuse on this Mac** next to `· run #N`.
3. Click it → queued→running→done; the done line reads `· fused N MB`.
   On the Mac: `ls backend/_training_runs/<N>/fused_model` exists (the
   fused bf16 dir — the real GGUF conversion is the Phase-4 line; an
   mlx-lm failure detail means the backend python lacks mlx-lm: run the
   companion inside the installer venv, cf. #14).
4. Restart the hub (job history clears) → *What lives on your Mac*
   adapter row STILL offers **Fuse on this Mac** — the durable door —
   and a fuse dispatched there adds a `fused` pointer row after the
   next report (#19's self-heal, now with a reason to fire).
5. Device card → Pull into Ollama: type `llama3.2:1b` → the job card
   streams `pull-progress` events → done reads
   `· llama3.2:1b is in Ollama`; confirm with `ollama list`.
6. Negatives — `bad model name` (a space) → inline "model must look
   like an Ollama tag …" and NO job card appears (422 never dispatches);
   companion offline → Pull disabled with "companion offline — start it
   on the Mac", never a silent dispatch.
7. Kill the companion mid-pull → the job flips to failed with a detail
   line; restart + re-pull succeeds.
Expect: the train→fuse loop closes web→Mac→web without touching a
terminal; every refusal is an in-page note, never a traceback or a
phantom job. Findings → this row.

## 21. S115 — the fuse paper trail (`docs/COMMIT-TRAIN-DECEMBER.md` S115 row)

Rides #20's tail (a completed Mac train + a `fuse`-scope grant give you
both doors and a run folder to inspect). **Run it BEFORE #18** — prune
deletes exactly the run folders whose trail this row reads. No new pip
deps (`companion/requirements.txt` unchanged); `git pull --ff-only` and
restart `llmtuner companion`.

1. Happy path: Train on this Mac (starter demo, 10 iters) → done →
   **Fuse on this Mac** → done reads `· fused N MB`. Then:
   ```bash
   cat backend/_training_runs/<N>/fuse-attempts.log
   ```
   Expect exactly one `===== fuse ok · <date time> · pid …` block with
   `returncode 0` and the RESULT line. The trail also rides #19's
   artifacts report — a `fused` row appears on the Bridge page.
2. Failure leaves evidence WITHOUT a fake: after a train finishes,
   ```bash
   mv backend/_training_runs/<N>/adapters /tmp/keep-adapters
   ```
   dispatch Fuse from the still-open job card → job flips **failed**.
   The card must show a `--- fuse.log tail ---` in the detail (or the
   honest one-liner when the failure is pre-export, e.g. "no adapter
   dir") **and** the `Full attempt record on the Mac:` path line.
   `tail -20 <that path>` → a `===== fuse failed ·` block carrying the
   full ERROR traceback. Then `mv` the adapters back and re-fuse → the
   log gains a second block (per-attempt history, newest last).
3. Real mlx failure (memory/disk): the detail must now show the mlx
   tool's own reason from `fused_model/fuse.log`, not the one-line
   `exited with code 1` shrug. Paste that block into issue #46 — the
   RCA finally has its evidence (paste-safe by construction: clipped,
   secrets never ride a fuse log).
4. Boundedness spot-check:
   ```bash
   python3 -c "open('backend/_training_runs/<N>/fuse-attempts.log','a').write('x'*1100000)"
   ```
   next fuse → `fuse-attempts.log.1` holds the old generation, the live
   file is fresh (≤ 1 MiB + exactly one generation, ever).
5. Torn-run honesty: kill the companion mid-fuse (Ctrl-C while the card
   runs) → the hub fails the job with its own reason; NO partial block
   appears in the record (the block is written when the attempt ends —
   a torn run leaves no corrupt entry). Restart + re-fuse succeeds.
Expect: every dispatched fuse — ok, failed, or timed-out — leaves one
bounded, human-readable block; the web card always names the record
path; #18 can still prune the folder afterwards (the trail lives
INSIDE the workspace and dies with it, by design). Findings → this row
+ issue #46.

---

Order to run them: 1 → 2 → 3 is one sitting on the repo checkout; 11 fits
the same sitting (needs only `llmtuner up`); 4 is the big E2E; 15 rides 4
(it IS Scripts A–C run from the v3 docs, so do it after 12 → 13 → 14 —
the palette half is no longer expected-fail: the S74 mount fix shipped and
the VPS was restarted at close); 16 rides 15 (two minutes inside the same
session); 17 rides 4/14 (same `llmtuner up` session — it trains through the
same machinery, ~10 min of training wait); 5 is best on
a clean machine or disposable user; 6–8 build on each other (installed
runtime → companion → bridge → artifacts) and 12 → 13 chain straight off 6–8
(same grant, then train); 14 rides any completed S50-era run's fused dir +
a local Ollama; **18 runs dead last — it deletes training folders, so every
artifact-reading row (4, 14, 15, 17, 19, 20, 21) must be ticked first**; 19 rides
the 12 → 13 chain (pairing + a Mac train produce its job rows and pointers
in the same sitting); 20 rides 19's tail (a finished Mac train + a
fuse/serve grant; the pull half needs a local Ollama) and must also be
ticked before 18 — prune deletes the very run folders 20 fuses; 21 rides
20's tail verbatim (same train→fuse loop, then the mv-adapters sabotage —
the trail lives inside the run folder, so 21 is read-only proof that #18
still runs last); 9–10 are
spike-only and don't block the v0.2 core.
