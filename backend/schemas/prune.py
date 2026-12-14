"""S107 (Prune the shelf): one report shape for every destructive cascade.

The three prune endpoints (training run / fine-tuned model / chat session)
share one payload so the UI can preview an action through dry_run=true and
then display EXACTLY the numbers the committed run returns — the S56
dedupe/merge discipline applied to deletes: never delete behind a vague
confirmation.
"""

from pydantic import BaseModel


class PruneResult(BaseModel):
    kind: str                # "training_run" | "fine_tuned_model" | "chat_session"
    id: int                  # the row this call targeted
    dry_run: bool            # True = nothing was written, these counts WILL match
    models_deleted: int      # fused-model records forgotten (run prune: 0 or 1)
    sessions_deleted: int    # compare sessions that were anchored on them
    messages_deleted: int    # transcript rows (incl. S75 error rows) inside those
    # Only run prunes touch disk: "absent" (no folder on this machine — always
    # true on the hosted box, S26), "present" (dry-run found it, real run will
    # remove it), "removed" (deleted with the run), "failed" (still there —
    # the record was pruned anyway; an honest tell, never a hidden one).
    workspace: str | None = None
