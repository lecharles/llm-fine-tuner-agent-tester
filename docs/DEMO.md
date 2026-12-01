# G1 Demo Run-Through v3 — full current loop incl. the bridge (S73 refresh)

**Gate:** the whole product loop end to end, now including the Phase 6
bridge. v2 (S14) covered `/welcome`, CSV/JSONL import (S12), the live loss
curve (S11), surfaced failures (H3), compare pickers + Ollama column (S13),
and the ~150-word cap (H4). **v3 adds everything through S72:** the starter
demo seed (S71), dataset export shapes (S61), `llmtuner serve` (S62/S70),
Settings (S64), guide bubbles (S65), FTS search + the ⌘K palette
(S67/S68), persisted compare ratings + leaderboard (S58), per-user run
serialization (S59) — and, the headline: **web → Mac train → results** over
the pairing bridge (S25/S49/S50/S51). Budget: **10–20 iters** for the demo,
**200–400** for a real tune (see `docs/QUICKSTART.md`).

## Variants

- **A. Mac (full)** — generate → import → train → export → serve → compare, local engines only.
- **B. VPS (partial)** — http://76.13.122.86:8090 — welcome → seed → generate → import → compare; training must refuse with 425. ~5 min.
- **C. Bridge (new in v3)** — hosted web shell drives a Mac: pair → train handoff → loss streams back → revoke kills it. ~15 min, needs A's Mac + B's VPS.

## Prereqs (all)

- Repo pulled to current `main`; server up (`llmtuner up` on Mac; keepalive runs :8090 on the VPS).
- Mac: Ollama running, MLX installed. No `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` needed — the ladder must fall through to local Ollama; that is the point.
- A scratch CSV handy: `demo-refunds.csv` with a header `question,answer` and 3 rows (any refund-policy Q&A; no real customer data).
- C extra: the VPS login is a DIFFERENT account than any local-mode user, and the Mac can reach the hub URL from its terminal.

## Script A — Mac (~20 min)

### 1. Welcome + account (2 min)
1. Open http://localhost:8000 — `/` must redirect to **/welcome**; sidebar's first entry is Welcome.
2. Sign up / sign in. **Expect (S71):** a 10-pair **starter demo** dataset (refund policy, `demo` badge) is already in Datasets — no manual seeding step; Welcome shows the "Run the starter demo" CTA with the iters ladder (10–20 smoke / 200–400 real).

### 2. Generate (3 min)
1. **Datasets → New dataset**, name `g1-demo-<initials>`.
2. Prompt: *"10 Q&A pairs about our refund policy: 30-day window, receipt required."*
3. Iters: **10** (smoke budget). Generate.
4. **Expect:** 10 pairs with local-Ollama source badges; no hang (ladder messages are visible).

### 3. Import (2 min)
1. Same dataset → **Import from file** → pick `demo-refunds.csv`.
2. **Expect:** the 3 pairs append immediately with `csv` source; a bad file (e.g. no `question` column) shows the 400 reason inline, and the existing pairs are untouched.

### 4. Train with live curve (8 min)
1. **Train**, pick `g1-demo-*`, iters **10–20**, start.
2. **Expect (S11/S51):** the loss curve appears on the run card, gains a point every poll tick while `running`, with axis labels (`iteration` / `loss`) and per-point hover tooltips (`iter N · loss 0.0000`).
3. **Expect (S59):** starting a second run while this one is active is refused (409 naming the blocking run); after it finishes, starts work again.
4. Failure behavior (H3): if the run dies, the card shows a **red error box** with the exception text + log tail — never silent. (`scripts/collect-run-logs.sh` gathers logs for the issue.)
5. On completion the model appears under **Models** as `g1-demo-*-qlora`; fuse/export yields GGUF.

### 5. Serve (2 min) — new in v3
1. `llmtuner serve --latest` — **Expect:** Modelfile written beside the GGUF, offline import smoke passes, next command printed.
2. With Ollama up: `llmtuner serve --latest --create` — **Expect (S70 fix):** `✅ ... ft-…` confirmed via `ollama list` (`name:tag` rows parse; a false "not in ollama list" on a successful create is the S62 bug — must NOT appear).

### 6. Compare (5 min) — extended in v3
1. **Compare**: col A = base model, col B = `g1-demo-*-qlora`.
2. Open the **OpenAI column's model dropdown** and pick `gpt-4o` (or `gpt-5.5`); same for Anthropic → `claude-sonnet-5`. (Skip if no keys — they then error in-column, which is itself a check.)
3. **Add an Ollama column** from the installed-model list (`llama3.2:1b`, or the `ft-…` model from step 5) — five columns.
4. Ask: *"Can I return this without a receipt after 40 days?"*
5. **Expect:** tuned column cites 30-day + receipt; base is generic; every answer ≈ ≤150 words (H4 cap); failed columns show their reason in-column AND it survives a reload (S75).
6. **Expect (S58):** 👍 the tuned answer, 👎 the base one — the thumb lights, the column heads show running `👍n 👎n`, and a session leaderboard strip ranks the columns; refresh the page: the votes are still there and the board matches.

### 7. Export + search (2 min) — new in v3
1. Dataset page → **Export** → JSONL and ShareGPT both download; the JSONL re-imports into a fresh dataset byte-for-byte in content.
2. Hit **⌘K**, type `receipt` — **Expect:** dataset + Q&A hits with snippet highlights (⌘K palette + Datasets inline search, S67/S68); a dataset you don't own and didn't share never appears.

## Script B — VPS (~5 min)

1. Open http://76.13.122.86:8090 → login (hard refresh first; H1 regression check).
2. **/welcome** renders; **Expect (S71):** signup seeds the 10-pair starter demo automatically; the Datasets page lists it with the `demo` badge.
3. Import the same `demo-refunds.csv` — **Expect:** appends fine on the shared instance.
4. Try to start training — **Expect:** **425 "training runs on the Mac app only"**, no doomed run created (H3 preflight).
5. Compare: no fine-tuned model here, so compare base vs the Ollama column vs any configured hosted columns. **Expect:** 150-word cap applies, in-column errors persist (H3).
6. **Settings** (S64): display name saves, session card shows the real auth mode + expiry, no red errors.

## Script C — Bridge: web → Mac train → results (~15 min) — new in v3

1. **Grant** — on the VPS web shell: **Bridge → device name `air-m1`, scopes
   `status` + `train` → Grant bridge access**. **Expect:** the one-time pairing
   sheet shows a `br1-…` token + the copyable
   `llmtuner companion --pair --hub http://76.13.122.86:8090` command
   (S49).
2. **Pair on the Mac** — in the checkout (or `~/.llmtuner`):
   ```bash
   llmtuner companion --pair --hub http://76.13.122.86:8090   # paste token when asked
   llmtuner companion                                          # dial out; leave running
   ```
   **Expect:** `✅ Paired "air-m1"`; a 0600 `~/.llmtuner/pair.json` (token NOT
   in argv/`ps`/history); Bridge badge flips **online** within ~15 s; **Probe**
   returns the capabilities row.
3. **Hand off a train** — VPS web → **Train** → pick the starter demo (or a
   VPS dataset) → iters **10–20** → **Train on this Mac**. **Expect:** the
   button is visible only while the Mac is online with `train` scope; job card
   goes `queued → running`; loss points stream into the S51 chart on the web
   (bounded chunks, cap never at risk); on completion the model row lands in
   History with the run's trail.
4. **Bytes stay local** (S26): **Bridge → artifacts** shows metadata pointers
   only (names/sizes/sha256); no hosted endpoint can read a `device_path`.
5. **Kill mid-job** — quit the companion while the job runs. **Expect:** the
   job flips to failed with a detail on the web card; a second queued job (if
   any) fails on the spot too.
6. **Revoke** — Bridge → **Revoke**. **Expect:** live socket dies instantly
   (badge → granted · offline, then gone), queued jobs fail, and re-running
   `llmtuner companion` fails the pre-flight with the one-shot 401 wording.
   Re-pairing needs a fresh grant.

## Pass criteria

- [ ] A: all steps complete with local engines only.
- [ ] A: starter demo seed present at signup (S71); loss curve visibly updates with labels + tooltips; any failure shows the red box.
- [ ] A: second run while active is refused (S59); CSV import appends; bad file gives a readable 400 with no data loss.
- [ ] A: tuned answer beats base on the refund question; all answers ≈ capped; ratings persist across reload and the leaderboard matches (S58/S75).
- [ ] A: `serve --create` confirms against real `ollama list` output (S70 — no false negative).
- [ ] B: login 200, seed/generate ok, import ok, train 425, compare ok, Settings ok.
- [ ] C: pair → online badge → probe → handoff with streamed loss → kill/revoke failure paths all behave.
- [ ] Total wall time: A < 35 min, B < 10 min, C < 20 min.

## If it fails

- Generation stalls → `ollama list`, then the ladder message text.
- Training 425 **on the Mac** → MLX missing; `llmtuner doctor`.
- Training silent → H3 regression; `scripts/collect-run-logs.sh`, file an issue.
- Ollama column list empty → Ollama down or `OLLAMA_BASE_URL` unset (S13); fix the service, not the UI.
- Compare empty column → read the in-column reason; verify engine auto-start.
- VPS login 401 → stale :8090 process (H1); `scripts/keepalive.sh status`, restart per the S55 runbook.
- "Train on this Mac" missing → Mac offline or grant lacks `train` scope; `llmtuner companion --status` shows the masked token + scopes (S49).
- Pair paste 401 with a fresh token → hub URL typo (must be the VPS origin, not `localhost`), or the grant was revoked; mint a new one.
- ⌘K returns nothing on the VPS → search wiring: `/api/search` must be 200 with a bearer (S73 flagged the un-mounted router; fixed in S74 — see ledger row).

Record run date + result in the commit body `Verification:` line; v1's G1
sign-off lives in the S4 commit (a9dc265); v2's in the S14 commit (424d01b).
