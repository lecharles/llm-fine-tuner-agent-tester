# Quickstart: Fine-tune your first model

This guide walks you through installing llmtuner and fine-tuning your first model. No coding required.

**v3 (S73, post-bridge refresh):** everything that shipped through the
companion bridge (S25/S49/S50), the starter demo seed (S71), dataset export
(S61), `llmtuner serve` (S62), Settings (S64) and search (S67/S68) is now
covered. **v3.1 (S117):** Step 6 grew the fuse + pull doors (S113) and the
fuse paper trail (S115); the full shipped-bridge reference is `docs/BRIDGE.md`.
New here? Do Steps 1–4 (~5 minutes, your account ships with demo
data) and you'll have a trained model the same day.

## What you'll need

- A Mac with Apple Silicon (M1, M2, M3, M4)
- At least 10GB of free disk space
- An internet connection (for downloading models and dependencies)

That's it. No Python knowledge, no terminal experience, no cloud accounts.

## Step 1: Install llmtuner

Open Terminal (you can find it in Applications → Utilities, or search with Spotlight).

Paste this command and press Enter:

```bash
curl -fsSL https://raw.githubusercontent.com/lecharles/llm-fine-tuner-agent-tester/main/install.sh | bash
```

This will:
- Check that you have Python 3.12+ (if not, it will tell you how to install it)
- Download the app to `~/.llmtuner`
- Set up everything it needs
- **Prompt you for API keys** (Anthropic for Q&A generation, OpenAI for compare chat)
- Create the `llmtuner` command

When it's done, you'll see a green checkmark and a message like "Installation complete!"

**About API keys:**
- The installer will ask for your Anthropic and OpenAI API keys
- These unlock features like auto-generating Q&A pairs and comparing against hosted models
- If you don't have them yet, press Enter to skip — you can add them later
- To get an Anthropic key: https://console.anthropic.com/
- To get an OpenAI key: https://platform.openai.com/api-keys

**If it says Python is missing or too old:**
- Install Python from https://www.python.org/downloads/
- Restart Terminal and try the install command again

**If it says `~/.local/bin is not on your PATH`:**
- Open `~/.zshrc` (or `~/.bashrc` if you use bash) in a text editor
- Add this line at the end: `export PATH="$HOME/.local/bin:$PATH"`
- Save and restart Terminal

## Step 2: Start the app

In Terminal, run:

```bash
llmtuner up
```

This will:
- Run a few checks (Apple Silicon, disk space, etc.)
- Set up the database
- Start the app on http://localhost:8000
- Open your browser automatically

You should see the llmtuner welcome screen.

**If the browser doesn't open automatically:**
- Open your browser manually and go to http://localhost:8000

### Optional: desktop-style app window

If you'd rather have a floating, tabless app window than a browser tab:

```bash
llmtuner app                 # 1100x800 window at 80,80
llmtuner app --size 1400x900 --position 100x60
llmtuner app --fresh         # isolated profile; use if Chrome is already open
llmtuner app --url http://localhost:8000  # explicit URL (e.g. VPS instance)
```

This opens the UI in Chrome/Chromium/Edge/Brave `--app` mode and falls back to
your default browser if none of those are installed. Note: macOS Chrome only
honors `--window-size`/`--window-position` when it launches fresh — add
`--fresh` if you already have Chrome running.

## Step 3: Create your account

Since you're running locally, the app is in "local mode" — no signup needed. You're automatically logged in as the local user.

**On the hosted instance** (e.g. the team VPS), open `/welcome` and sign up —
your new account is yours alone: nothing you create is visible to anyone else
unless you explicitly share it (see "What's next").

**If you see a login screen locally:**
- This means local mode isn't active. Run `llmtuner up` again, or check that `LOCAL_MODE=true` is set in your environment.

## Step 4: Your starter demo (new in v3)

You don't need any data to try your first run. **Every new account ships
with a 10-pair starter demo** — a refund-policy Q&A dataset ("**Starter
demo: refunds**", `Seed` badge) auto-seeded at signup (S71). Find it under
**Datasets**.

Deleted it, or joined before the seed shipped? The **Datasets** empty state
carries a **"Load starter demo"** button (S71 re-seed endpoint).

Ready to make it yours instead: **Datasets → New Dataset → "Generate from
Prompt"** — describe your use case in plain English ("A geography expert
that answers questions about world capitals") and the app writes the pairs.
Or add pairs by hand ("Add QA Pair"), or **Import from file** (CSV/JSONL
with a `question,answer` header).

**Tips for good QA pairs:**
- Be specific and clear
- Cover different variations of the same topic
- Include edge cases if relevant
- Aim for at least 20-50 pairs for a useful model

## Step 5: Train your model

Now the magic happens.

1. Click **Train** in the sidebar
2. Select your dataset (the starter demo works for a first run)
3. Choose a base model (the picker lists the full catalog; every entry is a
   4-bit MLX repo that trains with QLoRA and fuses via its bf16 twin):
   - **Llama 3.2 1B** — the default: faster, least memory, best first run
   - **Qwen2.5 0.5B / 1.5B / 3B** — strong multilingual (30+ languages); the
     0.5B is a featherweight for plumbing smoke tests
   - **Gemma 3 1B / 4B** — Google's small line; 1B is tiny, 4B is the
     lineup's quality ceiling and wants a 16 GB+ Mac
   - **Llama 3.2 3B** — the balanced quality bump for 16 GB+ Macs
   The hint under the picker explains the one you pick; runs on a model outside
   this catalog are refused with the list in the error.
4. Set the number of training iterations (the presets and hint bubbles carry
   the same guidance):
   - **10-20**: plumbing smoke test only (proves the pipeline, no real quality)
   - **200-400**: recommended for a usable model
   - **500+**: deep training, only after 200-400 gives good results
5. Click **Start training**

The training runs in the background and the run card grows a **live loss
curve** — axis-labeled, with per-point hover tooltips (`iter N · loss …`) —
one point per poll tick (S11/S51). If a run dies, the card shows a red error
box with the reason and log tail, never a silent stall (H3).

**One run at a time per user.** A second start while a run is active gets a
polite refusal naming the run in progress, and queued runs report their
position in line on the status payload (S59).

**Can I keep working while it trains?**
Yes. The training runs in the background. You can browse the app, add more data, or just wait.

**How long does it take?**
- 1B model, 50 iterations: ~2-5 minutes
- 3B model, 500 iterations: ~30-60 minutes
- Depends on your Mac and dataset size

## Step 6: Train from the web on your Mac (the bridge)

The hosted web shell can use your Mac's GPU — but **only** through an
explicit, scoped, revocable grant (Phase 6, ADR-001). Nothing on the server
can touch your machine until you say so.

1. **Grant** — open the hosted site, click **Bridge** in the sidebar:
   name your device (e.g. `air-m1`), tick the allowed scopes (`status`,
   `train`, …), press **Grant bridge access**. A one-time pairing token
   (`br1-…`) appears — it is shown exactly once.
2. **Pair, on the Mac** — in the llmtuner checkout (or `~/.llmtuner`):

   ```bash
   llmtuner companion --pair --hub https://<host>
   ```

   Paste the token when asked (it's never echoed and never lands in your
   shell history). Expect `✅ Paired "air-m1"`. Then keep the line open:

   ```bash
   llmtuner companion
   ```

   The Bridge page flips to an **online** badge within one heartbeat (~15 s).
3. **Hand off a training** — on the hosted Train page, once your Mac is
   online with the `train` scope, a **Train on this Mac** button appears
   under Start training. The job queues, then runs **on the Mac** via MLX,
   and the loss points stream back into a live job card on the web — the
   same curve you'd see locally. No syncing needed beforehand: the
   dataset's pairs ride inside the job and the companion writes them into
   the Mac's local database as a `bridge`-source dataset (S50).
4. **Keep going from the same cards (S113)** — a finished Mac-train card
   offers **Fuse on this Mac** (and so does each adapter row in the Bridge
   page's *What lives on your Mac* ledger); with the `serve` scope granted,
   every device card offers **Pull into Ollama** to stage base models on
   the Mac. Both are 202-and-poll jobs like the train — progress streams
   into *Recent Mac jobs*, and a failed fuse leaves an attempt record
   (`fuse-attempts.log`) plus the real mlx output on the card (S115).
5. **Revoke** — one click kills the live connection on the spot, fails any
   queued jobs, and burns the token. Re-pairing requires a fresh grant.

Bytes stay on the Mac: the hosted side keeps your account, datasets, run
history, and *metadata pointers* to device artifacts — never the weights
themselves (S26). That's why serving a trained model happens on the Mac
(Step 8).

## Step 7: Test your model

Once training is complete, compare your fine-tuned model against others.

1. Click **Compare** in the sidebar
2. Your fine-tuned model is already selected
3. Choose comparison models:
   - The base model (untuned)
   - An OpenAI model (e.g. GPT-4o)
   - An Anthropic model (e.g. Claude)
   - An Ollama column (any locally served model) — if Ollama is up
4. Type a question in the chat box
5. See how the columns respond side-by-side

All columns answer in ≤150 words, so comparisons stay fair and readable
(H4). Rate every reply with **👍/👎** — ratings persist across reloads and a
**session leaderboard** ranks the columns (S58). A column that fails shows
its reason in-column and survives a refresh (S75).

**What to look for:**
- Does your fine-tuned model answer in the style you taught it?
- Is it more accurate on your specific topic than the base model?
- How does it compare to the big hosted models?

## Step 8: Export and serve (optional)

**Export a dataset** — open a dataset → Export card → **JSONL** (the app's
own import format, round-trips cleanly) or **ShareGPT** (`conversations`
shape for LLaMA-Factory/axolotl-style tooling) (S61).

**Serve the model on your Mac via Ollama** — after exporting GGUF:

```bash
llmtuner serve --latest                 # writes a Modelfile beside the GGUF
llmtuner serve --latest --create        # + ollama create + confirms the tag
```

Then chat with it like any Ollama model (`ollama run ft-…`). `--name`,
`--quantize` and `--out` are there when you want them; the run card's
Models entry carries the same export/serving trail (S62/S70).

## Finding things

Typing is optional: **⌘K (or Ctrl+K)** anywhere opens the command palette —
jump to any page, or search across your datasets and every Q&A pair you can
see (server-side full-text, stemming included: "training" finds "train";
public-of-others is searched too, private rows of others never are)
(S67/S68). The Datasets page has the same search inline with highlighted
snippets.

## Account & Settings

**Settings** (sidebar) holds your display name, password change, a truthful
session readout (how *this* request authenticated and when its token
expires), and your bridge grants with one-click revoke (S64). Hint bubbles
throughout the app (the little `?` icons — Welcome, Library, History,
Settings) explain the non-obvious parts in plain words (S65).

## Troubleshooting

**"Not enough disk space"**
- Free up at least 10GB
- Models and training artifacts take space
- You can delete old training runs in `~/.llmtuner/training_runs/`

**Training fails with "Out of memory"**
- Switch to a smaller base model (the picker's catalog runs ~0.5B → 4B —
  Llama 1B or Qwen 0.5B are the lightest paths)
- Reduce the number of iterations
- Close other apps to free up memory

**App won't start**
- Run `llmtuner doctor` to check prerequisites
- Make sure you're on Apple Silicon (M1/M2/M3/M4)
- Check that port 8000 isn't in use: `lsof -i :8000`

**Browser shows a blank page**
- Hard refresh: Cmd+Shift+R
- Check the browser console for errors (F12 → Console)
- Try a different browser

**The Mac won't pair / "Train on this Mac" never appears**
- The companion must be running (`llmtuner companion`) and the grant must
  include the `train` scope — check the Bridge page badge first.
- Token lost? Revokes are cheap: revoke the grant, mint a fresh one.
- Companion rejected at paste time → the grant was revoked or expired;
  there is no silent retry loop (that's by design, S49).

**Need help?**
- Open an issue on GitHub: https://github.com/lecharles/llm-fine-tuner-agent-tester/issues
- Include the output of `llmtuner doctor` and any error messages

## What's next?

- **More datasets**: create datasets for different use cases; dedupe and
  merge overlapping ones from the dataset page (S56)
- **Better training**: experiment with more iterations, larger models, the
  Advanced panel (LoRA rank and friends, S34)
- **Share your work**: set a dataset or model **public** and it appears in
  the **Library** with an owner profile line — read-only for everyone else
  (S31/S53)
- **Keep the loop local**: bridge (Step 6) means the web shell and the
  silicon can live on different machines, on your terms

## Uninstalling

To remove llmtuner:

```bash
rm -rf ~/.llmtuner
rm ~/.local/bin/llmtuner
```

That's it. No traces left behind.
