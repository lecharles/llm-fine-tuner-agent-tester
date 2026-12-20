import re

from pydantic import BaseModel, Field, field_validator

from core.bridge import JOB_KINDS

# S26 (#29): the artifact kinds a device may report metadata about. These
# rows are POINTER ONLY — the bytes stay on the device; nothing host-side
# ever resolves `device_path` against a filesystem.
ARTIFACT_KINDS = ("adapter", "fused", "gguf", "trainlog")
ARTIFACT_ITEMS_MAX = 200


class DeviceArtifactItem(BaseModel):
    """One entry of a companion's `artifacts` manifest frame."""

    device_run_id: int = Field(ge=0)
    kind: str
    name: str = Field(min_length=1, max_length=120)
    base_model: str | None = Field(default=None, max_length=200)
    size_bytes: int | None = Field(default=None, ge=0)
    sha256: str | None = None
    device_path: str | None = Field(default=None, max_length=500)

    @field_validator("kind")
    @classmethod
    def kind_known(cls, v: str) -> str:
        if v not in ARTIFACT_KINDS:
            raise ValueError(f"unknown artifact kind {v!r} (allowed: {', '.join(ARTIFACT_KINDS)})")
        return v

    @field_validator("sha256")
    @classmethod
    def sha_is_hex(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip().lower()
        if len(v) != 64 or any(c not in "0123456789abcdef" for c in v):
            raise ValueError("sha256 must be 64 hex chars")
        return v


class ArtifactsFrame(BaseModel):
    """`{"type":"artifacts","items":[...]}` inbound frame (S26)."""

    type: str
    items: list[DeviceArtifactItem] = Field(min_length=1, max_length=ARTIFACT_ITEMS_MAX)

    @field_validator("type")
    @classmethod
    def must_be_artifacts(cls, v: str) -> str:
        if v != "artifacts":
            raise ValueError("type must be 'artifacts'")
        return v


class BridgePairRequest(BaseModel):
    """POST /api/bridge/pair body (S49, the CLI redemption half of the bridge).

    `llmtuner companion --pair` pastes the one-time token here *before* it
    dials the WS hub, so the user gets a clear one-shot error instead of a
    silent reconnect loop. The token travels in the body only — never in a
    URL — matching the hello-frame design; only its sha256 exists server-side.
    """

    token: str = Field(min_length=6, max_length=200)

    @field_validator("token")
    @classmethod
    def shaped_like_a_token(cls, v: str) -> str:
        v = v.strip()
        if not v.startswith("br1-"):
            raise ValueError("pairing tokens start with 'br1-' (copy the whole token from the Bridge page)")
        return v


class BridgePermissionCreate(BaseModel):
    """POST /api/bridge/permissions body (S25, issue #28).

    This request *is* the consent act: the scopes picked here are exactly
    what the paired Mac may run, and nothing else. The response returns the
    pairing token once; only its sha256 is ever stored.
    """

    name: str = Field(min_length=1, max_length=60)
    scopes: list[str]

    @field_validator("scopes")
    @classmethod
    def scopes_known(cls, v: list[str]) -> list[str]:
        cleaned = sorted(set(v))
        if not cleaned:
            raise ValueError("pick at least one scope")
        unknown = [s for s in cleaned if s not in JOB_KINDS]
        if unknown:
            raise ValueError(f"unknown scope(s): {', '.join(unknown)}")
        return cleaned


class BridgeTrainRequest(BaseModel):
    """POST /api/bridge/permissions/{id}/train body (S50, train handoff).

    Mirrors the S33 TrainingRunCreate bounds so the hosted form and the
    bridge ask cannot mean different things; `iters` etc. ride to the
    companion's payload unchanged. base_model is optional — on a Mac the
    installer's mlx defaults apply when it is absent.
    """

    dataset_id: int = Field(ge=1)
    iters: int = Field(300, ge=1, le=5000)
    lora_rank: int = Field(8, ge=1, le=128)
    lora_alpha: int = Field(16, ge=1, le=256)
    learning_rate: float | None = Field(None, gt=0, le=1)
    base_model: str | None = Field(None, max_length=200)


# S113: the fuse + serve handoffs. Both ride the SAME hub machinery as
# train (dispatch_job + in-memory JobRecord + the web poller); only the
# payload shape and the consent gate are new. The `run_id` here is the
# Mac-LOCAL run id — the companion reports it in the train job's result
# (and in S26 artifact pointers); hosted run ids mean nothing to it.

class BridgeFuseRequest(BaseModel):
    """POST /api/bridge/permissions/{id}/fuse body (S113, fuse handoff).

    `run_id` addresses a training run ON THE DEVICE (its adapter workspace
    is what gets fused); the companion refuses with a clean job failure if
    no such run exists there. Bounds mirror the device-side trainer's ids —
    a negative or zero id is a client bug, never a dispatch."""

    run_id: int = Field(ge=1)


# Ollama tags on the wire: `llama3.2:1b`, `hf.co/org/model:q4_K_M`, plain
# names. Everything outside this class (spaces, quotes, shell metachars,
# leading dots/dashes that an exec could misread as a flag) is a 422 BEFORE
# any frame is built — the companion already runs ollama without a shell,
# but the hub is the place where the contract lives.
_MODEL_TAG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/@:-]{0,119}$")


class BridgeServeRequest(BaseModel):
    """POST /api/bridge/permissions/{id}/serve body (S113, ollama pull).

    Takes `{model}` — a base-model tag to pull into the device's Ollama —
    matching the companion's job_serve contract exactly. Serving a fused
    artifact under a tag is the run_id branch the companion rejects today
    (#29); this schema never offers it, so the honest answer stays at the
    device edge instead of a doomed dispatch."""

    model: str = Field(min_length=1, max_length=120)

    @field_validator("model")
    @classmethod
    def shaped_like_an_ollama_tag(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("model name is required, e.g. llama3.2:1b")
        if not _MODEL_TAG_RE.match(v):
            raise ValueError(
                "model must look like an Ollama tag (letters, digits and "
                "the chars . _ / @ : -; no spaces), e.g. llama3.2:1b"
            )
        return v
