import { Link } from "react-router-dom";
import type { ReactNode } from "react";
import {
    BookOpen, Database, Cpu, Columns3, Cable, Boxes, Share2,
    Keyboard, Lightbulb, Flame, ArrowRight,
} from "lucide-react";

// S102 — the in-app handbook. Closes the ROADMAP "Product depth" box
// ("In-app guides explaining fine-tuning, dataset design, hyperparameters,
// export, and testing"): the knowledge lived in docs/ (QUICKSTART, GLOSSARY,
// DEMO) where only terminal people find it, and in S30/S65 hover bubbles
// where it can only whisper. This page states it in full, inside the shell,
// on a real route you can link to (`/guides#g-<section>` deep links jump the
// sticky rail, which is what this page's own TOC uses). Every claim is the
// shipped behavior — slices are cited in comments so the next checkpoint can
// audit them.
// Structure: sticky TOC rail + long-scroll sections. Deep links work from
// day one (`/guides#g-<section>` anchors, browser-native jump; sections
// carry scroll-margin so the sticky rail never eats a heading).
// Keyboard-first per S19: real anchors in the TOC (tabbable, announced),
// content is plain text — nothing is trapped behind hover.
// Dependency-free, like everything in this frontend.

const SECTIONS: { id: string; label: string; Icon: typeof Database }[] = [
    { id: "g-loop", label: "The loop", Icon: Flame },
    { id: "g-finetune", label: "Fine-tuning in plain words", Icon: Lightbulb },
    { id: "g-datasets", label: "Dataset design", Icon: Database },
    { id: "g-iters", label: "Iters & hyperparameters", Icon: Cpu },
    { id: "g-testing", label: "Testing your model", Icon: Columns3 },
    { id: "g-serving", label: "Models, export & serving", Icon: Boxes },
    { id: "g-bridge", label: "Bridge: train on your Mac", Icon: Cable },
    { id: "g-sharing", label: "Library & sharing", Icon: Share2 },
    { id: "g-keys", label: "Keyboard & shortcuts", Icon: Keyboard },
];

function Tip({ children }: { children: ReactNode }) {
    // One "do this first" line per section — the actionable spine, teal.
    return <div className="guides-tip">{children}</div>;
}

export default function Guides() {
    return (
        <div className="page guides">
            <div className="page-eyebrow" style={{ color: "var(--accent-guide)" }}>
                <BookOpen size={13} aria-hidden="true" style={{ verticalAlign: "-2px" }} /> Handbook
            </div>
            <h1 className="page-title">Guides</h1>
            <div className="page-sub">
                Everything the app does, in the order you'll need it — no terminal,
                no docs folder, no guessing. Short on time? Read the teal lines.
            </div>

            <div className="guides-grid">
                <nav className="guides-toc" aria-label="Handbook sections">
                    {SECTIONS.map(({ id, label, Icon }) => (
                        <a key={id} href={`#${id}`} className="guides-toc-link">
                            <Icon size={13} aria-hidden="true" />
                            <span>{label}</span>
                        </a>
                    ))}
                </nav>

                <div className="guides-body">
                    {/* ---- 1 · The loop -------------------------------- */}
                    <section className="card guides-section" id="g-loop">
                        <h2 className="guides-h2">The loop</h2>
                        <p>
                            LLM Tuner is one loop, four moves: <strong>bring knowledge</strong>{" "}
                            (a dataset of question-and-answer pairs), <strong>train</strong> a small
                            model on it, <strong>compare</strong> the tuned model against its own
                            untuned base, then <strong>use</strong> it — export, serve, share. Repeat
                            with better data; the model follows the data.
                        </p>
                        <Tip>
                            Your account ships with a 10-pair starter demo (a refund-policy story).
                            Open <Link to="/train">Train</Link> and run it for 10–20 iters — a few
                            minutes, and you've completed the whole loop once. Then bring your own data.
                        </Tip>
                        <ul className="gs-points guides-points">
                            <li><Link to="/datasets">Datasets</Link> — create, generate, import, dedupe, merge, export.</li>
                            <li><Link to="/train">Train</Link> — pick a dataset, pick iters, watch the loss live.</li>
                            <li><Link to="/compare">Compare</Link> — up to four columns answering the same question.</li>
                            <li><Link to="/models">Models</Link> — fused models and what you can do with them.</li>
                            <li><Link to="/history">History</Link> — every past run, with its loss replayable.</li>
                            <li><Link to="/bridge">Bridge</Link> — pair the Mac that does the training.</li>
                        </ul>
                    </section>

                    {/* ---- 2 · Fine-tuning ------------------------------ */}
                    <section className="card guides-section" id="g-finetune">
                        <h2 className="guides-h2">Fine-tuning in plain words</h2>
                        <p>
                            A base model (Llama, Qwen or Gemma — the Train page's picker holds the
                            catalog, downloaded once to your Mac) already knows a
                            huge amount — but not <em>your</em> material. Fine-tuning teaches it your
                            Q&amp;A pairs by training a small <strong>adapter</strong> (LoRA) on top:
                            the base weights stay frozen, only the add-on changes, which is why a phone
                            class of hardware can do this at all. LLM Tuner uses <strong>QLoRA</strong>{" "}
                            — the same trick against a 4-bit quantized base — to halve the memory again.
                        </p>
                        <p>
                            When a run finishes, the adapter is <strong>fused</strong> back into the
                            base to produce one standalone fine-tuned model — that fused model is what
                            Compare chats with and what <code>llmtuner serve</code> hands to Ollama.
                        </p>
                        <Tip>
                            You never tune hyperparameters to start. One knob — iters — plus good data.
                            That is deliberate: the product is "easy as a guitar tuner".
                        </Tip>
                    </section>

                    {/* ---- 3 · Dataset design --------------------------- */}
                    <section className="card guides-section" id="g-datasets">
                        <h2 className="guides-h2">Dataset design</h2>
                        <p>
                            The dataset <em>is</em> the model's education. A few rules that hold every
                            time (the same ladder docs/RESEARCH_DATASETS.md landed on):
                        </p>
                        <ul className="gs-points guides-points">
                            <li>
                                <strong>Phrasing variety beats volume.</strong> Ten questions asked
                                twelve ways teach more than ten questions asked once. Target 50–300
                                pairs for a first real tune; quality over counts.
                            </li>
                            <li>
                                <strong>Answers are the lesson.</strong> Write them the way you want
                                the model to answer — tone included. Prompt masking means the model
                                is graded on the answer, not on repeating the question.
                            </li>
                            <li>
                                <strong>Cover the edges.</strong> Add the questions you're afraid of
                                ("what happens after 40 days?"), not just the easy center of the topic.
                            </li>
                            <li>
                                <strong>Dedupe before you train.</strong> Duplicates make the model
                                over-confident in whatever they repeat. The dataset page runs an
                                exact-match dedupe (oldest copy kept): a dry run reports the exact
                                duplicate count (with a preview) before anything is deleted.
                            </li>
                            <li>
                                <strong>Merge related sets.</strong> Two half-datasets become one
                                better one; the merge moves only the pairs that don't already exist
                                in the target, and previews the numbers first.
                            </li>
                        </ul>
                        <p>
                            Three ways to fill a dataset: <strong>Generate</strong> from a plain-English
                            use-case prompt (a model drafts Q&amp;A pairs through a fallback ladder, so one
                            provider being down doesn't stop you); <strong>import</strong> a Hugging Face
                            dataset; or <strong>add pairs by hand</strong>. Opening a dataset with no
                            prompt auto-drafts a starter from its name and description — review it,
                            edit if you like, nothing saves until you press Save prompt.
                        </p>
                        <Tip>
                            Test your prompt questions before mass-generating: generate ~10, read every
                            answer like a grader, then scale up. Generated pairs are drafts — the edit
                            pass is where quality actually comes from.
                        </Tip>
                    </section>

                    {/* ---- 4 · Iters ------------------------------------ */}
                    <section className="card guides-section" id="g-iters">
                        <h2 className="guides-h2">Iters &amp; hyperparameters</h2>
                        <p>
                            <strong>Iters</strong> (iterations) = training steps. One step learns from
                            one batch. It's the only number you must choose, and the ladder is
                            documented on the Train page itself:
                        </p>
                        <ul className="gs-points guides-points">
                            <li><strong>10–20</strong> — smoke test. Proves the pipeline end to end. Loss barely moves; that's fine, that's the point.</li>
                            <li><strong>200–400</strong> — the real tune for small datasets. Loss should fall and flatten.</li>
                            <li><strong>500+</strong> — only after 200–400 already shows good loss, or you're paying for memorization.</li>
                        </ul>
                        <p>
                            Reading the loss curve: the y axis is loss (lower = the model matches your
                            answers better), the x axis is the iteration; hover any point for its
                            exact value. A healthy curve falls fast early, then flattens. A flat line
                            means the model isn't learning (often: too few iters, or contradictory
                            data). A curve that falls then climbs back is overfitting — fewer iters,
                            more data variety.
                        </p>
                        <p>
                            Runs are <strong>serialized per user</strong>: one active run at a time —
                            a second start is refused until the first finishes, and the refusal names
                            the run in the way (with a button that walks you to it). A queued run
                            shows its <strong>place in line</strong> on the card, so you always know
                            what you're waiting on. Every finished run keeps its log;{" "}
                            <Link to="/history">History</Link> replays its loss curve without retraining.
                        </p>
                        <Tip>
                            When a run fails, the run card explains it: matched rules first, free and
                            offline; an <strong>Ask AI</strong> button escalates what the rules didn&rsquo;t
                            catch. The explainer lives on the live card <em>and</em> on every past run
                            in <Link to="/history">History</Link> — you never have to read a raw
                            traceback to know what to change.
                        </Tip>
                    </section>

                    {/* ---- 5 · Testing ---------------------------------- */}
                    <section className="card guides-section" id="g-testing">
                        <h2 className="guides-h2">Testing your model</h2>
                        <p>
                            Training a model you never interrogate is theater. <Link to="/compare">Compare</Link>{" "}
                            puts up to four columns beside each other — your fine-tuned model, its same
                            base model with no training (the control that isolates what your data did),
                            and two hosted models for scale. Ask the questions you held back during
                            dataset design and watch who answers like you.
                        </p>
                        <ul className="gs-points guides-points">
                            <li>
                                <strong>It's a real chat.</strong> Each column threads its own history —
                                the model sees only its own previous replies plus the shared user turns.
                                Long sessions are capped to the newest turns inside the local model's
                                window, and the page tells you plainly when trimming happened; the stored
                                transcript is never cut.
                            </li>
                            <li>
                                <strong>Rate every answer.</strong> 👍/👎 under each reply builds a live
                                session leaderboard per column. Ratings persist — reload and the score
                                survives, as do failed columns (they show a ⚠ bubble instead of silently
                                vanishing).
                            </li>
                            <li>
                                <strong>Nothing is lost.</strong> Recent compares appear as chips; click
                                one to resume the session — transcript, leaderboard and model picks all
                                restored.
                            </li>
                        </ul>
                        <Tip>
                            The honest first test: ask the fine-tuned column something its dataset
                            teaches in its own words, and ask the base column the same thing. If the
                            two read the same, train more iters or fix the data — don't ship on hope.
                        </Tip>
                    </section>

                    {/* ---- 6 · Models, export & serving ------------------ */}
                    <section className="card guides-section" id="g-serving">
                        <h2 className="guides-h2">Models, export &amp; serving</h2>
                        <p>
                            A finished run leaves you a fused model on the <Link to="/models">Models</Link>{" "}
                            page. From there the product deliberately gives you <em>files</em>, never a
                            lock-in:
                        </p>
                        <ul className="gs-points guides-points">
                            <li>
                                <strong>Export any dataset</strong> as JSONL — the app's own import
                                dialect, so a file re-uploads as-is — or ShareGPT shape for the
                                wider fine-tuning ecosystem (LLaMA-Factory and friends).
                            </li>
                            <li>
                                <strong>Serve with Ollama</strong>: on the machine that holds the weights,{" "}
                                <code>llmtuner serve --latest</code> writes a Modelfile, smoke-checks it
                                offline, and prints the exact <code>ollama create</code> command;{" "}
                                <code>--create</code> runs it and confirms the model shows up in{" "}
                                <code>ollama list</code>. After that, your tuned model is a normal local
                                Ollama model any tool can reach.
                            </li>
                            <li>
                                <strong>Or preview it in the browser first</strong>: every card on the{" "}
                                <strong>Models</strong> page has a <em>Serve</em> panel (S106) — the
                                exact Modelfile for that row with an optional import-time quantize,
                                copy buttons for the file and the <code>ollama create</code> line, and
                                the honest next-step hint when the GGUF conversion hasn't happened yet.
                                The panel renders text only — the create command still runs on the
                                Mac that owns the bytes.
                            </li>
                            <li>
                                <strong>Adapters and artifacts stay on the machine that trained them.</strong>{" "}
                                The hosted site stores account + metadata only — that's the S26 rule, and
                                it's why Models shows pointers, not bytes.
                            </li>
                        </ul>
                        <Tip>
                            Training needs Apple Silicon — that's the whole reason the bridge exists.
                            If this tab is the online app, the Mac half runs over the{" "}
                            <a href="#g-bridge">Bridge</a>.
                        </Tip>
                    </section>

                    {/* ---- 7 · Bridge ----------------------------------- */}
                    <section className="card guides-section" id="g-bridge">
                        <h2 className="guides-h2">Bridge: train on your Mac</h2>
                        <p>
                            The hosted app and your Mac are two halves of one product, tied by an
                            explicit, revocable permission — nothing happens on your hardware until
                            you say so:
                        </p>
                        <ul className="gs-points guides-points">
                            <li>
                                <strong>Grant</strong> on the <Link to="/bridge">Bridge</Link> page: pick a
                                device name and the scopes it may serve (status, train, …), and copy the
                                pairing command.
                            </li>
                            <li>
                                <strong>Pair</strong> on the Mac: paste the command, paste the token when
                                asked. The token never enters shell history or the process list; the
                                pairing file is written 0600 in <code>~/.llmtuner</code>.
                            </li>
                            <li>
                                <strong>Run the companion</strong> (<code>llmtuner companion</code>): it
                                dials out over one WebSocket — no ports opened on your machine — and
                                beats every 15 seconds. The Bridge page shows an online badge.
                            </li>
                            <li>
                                <strong>Hand off work:</strong> "Train on this Mac" on the Train page
                                queues a job over the bridge; status and the loss points stream back
                                into a live job card, exactly like a local run. A finished card can
                                dispatch the next step — <strong>Fuse on this Mac</strong> — with no
                                terminal involved (the same door lives on the pointer ledger's
                                adapter rows, so it works even after a hub restart).
                            </li>
                            <li>
                                <strong>Pull, not just push:</strong> with <code>serve</code> granted,
                                every device card on the Bridge page gets a <strong>Pull into
                                Ollama</strong> row — it queues <code>ollama pull</code> on the Mac,
                                checks the tag landed, and streams the progress back as job events,
                                so base models are on the device before you compare against them.
                            </li>
                            <li>
                                <strong>One page, two memories:</strong> the Bridge page keeps{" "}
                                <em>Recent Mac jobs</em> (status, loss replay, failure detail — an open
                                card updates faster than the ~15 s page tick) and{" "}
                                <em>What lives on your Mac</em>, the pointer ledger — forgetting a
                                pointer only tidies the hosted list, since the bytes were never
                                hosted; reconnecting re-reports whatever is still on disk.
                            </li>
                            <li>
                                <strong>Failures leave evidence:</strong> a failed Mac fuse keeps a
                                bounded attempt record (<code>fuse-attempts.log</code>) in the run
                                folder on your Mac, and the job card shows the path plus the tail of
                                the mlx tool output — the real reason, not just an exit code.
                            </li>
                            <li>
                                <strong>Revoke kills it now:</strong> revoking a grant (Bridge or{" "}
                                <Link to="/settings">Settings</Link>) drops the live
                                connection on the spot and fails its queued jobs with reasons. Re-pairing
                                needs a fresh grant.
                            </li>
                        </ul>
                        <Tip>
                            Kill the companion mid-train and the job reports the truth — it fails with
                            detail rather than pretending. A flaky Wi-Fi is visible, never silent.
                        </Tip>
                    </section>

                    {/* ---- 8 · Sharing ---------------------------------- */}
                    <section className="card guides-section" id="g-sharing">
                        <h2 className="guides-h2">Library &amp; sharing</h2>
                        <p>
                            Anything you make can stay private or join the <Link to="/library">Library</Link>.{" "}
                            Public datasets show everyone their description, use-case prompt, and a
                            bounded read-only Q&amp;A preview with your profile line — but the library is{" "}
                            <strong>never a side door</strong>: viewers can't edit, generate into, or
                            export through someone else's rows. Models carry metadata (who trained what,
                            on how much data); the weights themselves stay on your machine, as always.
                        </p>
                        <Tip>
                            Sharing is a switch you can flip back. Private → public → private changes
                            only visibility, never content.
                        </Tip>
                    </section>

                    {/* ---- 9 · Keyboard --------------------------------- */}
                    <section className="card guides-section" id="g-keys">
                        <h2 className="guides-h2">Keyboard &amp; shortcuts</h2>
                        <ul className="gs-points guides-points">
                            <li>
                                <strong>⌘K / Ctrl+K</strong> anywhere: the command palette — jump to a
                                page or search datasets and Q&amp;A pairs by content (stemmed, prefix-
                                aware; it only finds what you're allowed to read).
                            </li>
                            <li>
                                <strong>Tab from the top of any page</strong> hits a "Skip to content"
                                link before the nav, and every hover hint in the app is also keyboard-
                                reachable — focus it and the bubble opens.
                            </li>
                            <li>
                                <strong>Theme</strong> cycles system → light → dark in the sidebar;
                                "system" follows your OS, and the choice carries all the way into the
                                API docs pages at <code>/docs</code>.
                            </li>
                        </ul>
                        <Tip>
                            Stuck anywhere in the app? ⌘K, type a word from what you're looking at,
                            and go there. The palette searches the same index the server does.
                        </Tip>
                    </section>

                    <div className="guides-foot">
                        <ArrowRight size={13} aria-hidden="true" />
                        The long-form versions of all of this live in the repo:{" "}
                        <code>docs/QUICKSTART.md</code>, <code>docs/GLOSSARY.md</code>,{" "}
                        <code>docs/BRIDGE.md</code>, <code>docs/DEMO.md</code> — this page is the map,
                        those are the territory.
                    </div>
                </div>
            </div>
        </div>
    );
}
