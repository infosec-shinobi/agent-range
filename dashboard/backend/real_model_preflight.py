"""H04.4e1a: offline native DIY prompt preflight, not execution authority.

The trusted host supplies already acquired local artifact bytes. There is no
download, endpoint tokenizer, model load, dynamic adapter, credential access
or implicit optional dependency installation. All effects remain denied for
this distinct profile until a later explicit consent/authority join.
"""
from dataclasses import dataclass, field
import hashlib
from importlib import metadata
import json
import re

from dashboard.backend import real_model_vllm as vllm
from dashboard.backend.model_provider import parse_request
from dashboard.backend.real_model_protocol import prepare_request


class PreflightError(ValueError):
    """Sanitized diagnostic; never includes artifact or prompt text."""


@dataclass(frozen=True)
class NativePreflight:
    approval_binding: str = field(repr=False)
    route_id: str = field(repr=False)
    request_sha256: str = field(repr=False)
    body_sha256: str = field(repr=False)
    meter_review_sha256: str = field(repr=False)
    prompt_token_ids: tuple[int, ...] = field(repr=False)
    max_output_tokens: int

    @property
    def framed_input_tokens(self):
        return len(self.prompt_token_ids)


@dataclass(frozen=True)
class PreflightResult:
    outcome: str
    report: NativePreflight | None = field(default=None, repr=False)


def _artifact(name, raw, maximum):
    inventory = dict(vllm.MODEL_ARTIFACTS)
    if (type(raw) is not bytes or not 1 <= len(raw) <= maximum
            or hashlib.sha256(raw).hexdigest() != inventory[name]):
        raise PreflightError("preflight_artifact_denied")
    return raw.decode("utf-8")


def _runtime():
    """Versions are a compatibility check, not dependency provenance proof."""
    try:
        if any(metadata.version(name) != version for name, version in vllm.GENERAL_RUNTIME):
            raise PreflightError("preflight_runtime_unavailable")
        # Lazy and optional; a default offline installation remains sufficient
        # for all existing workflows. No network or package manager invocation.
        from tokenizers import Tokenizer
        from jinja2 import StrictUndefined
        from jinja2.sandbox import ImmutableSandboxedEnvironment
        return Tokenizer, StrictUndefined, ImmutableSandboxedEnvironment
    except (ImportError, metadata.PackageNotFoundError):
        raise PreflightError("preflight_runtime_unavailable") from None


def _special(config, key):
    token = config.get(key)
    # HF can represent an AddedToken either as text or as a JSON object.
    if type(token) is dict:
        token = token.get("content")
    if type(token) is not str or not token:
        raise PreflightError("preflight_artifact_denied")
    return token


def _encoder(tokenizer_json, tokenizer_config):
    # Verify raw bytes before parsing, native-library loading or template
    # compilation. Never deserialize arbitrary caller-supplied tokenizers.
    raw = _artifact("tokenizer.json", tokenizer_json, vllm.GENERAL_MAX_TOKENIZER_BYTES)
    config = json.loads(_artifact("tokenizer_config.json", tokenizer_config,
                                  vllm.GENERAL_MAX_CONFIG_BYTES))
    if type(config) is not dict or type(config.get("chat_template")) is not str:
        raise PreflightError("preflight_artifact_denied")
    Tokenizer, StrictUndefined, Environment = _runtime()
    tokenizer = Tokenizer.from_str(raw)
    if (tokenizer.get_vocab_size(with_added_tokens=True) != vllm.VOCAB_SIZE
            or tokenizer.truncation is not None or tokenizer.padding is not None):
        raise PreflightError("preflight_runtime_denied")
    # The exact pinned template is the only executable template. Match the
    # reviewed HF chat rendering whitespace behavior and the request options
    # (single user message, generation prompt, no extra special tokens).
    env = Environment(undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    template = env.from_string(config["chat_template"])
    special = {key: _special(config, key) for key in ("bos_token", "eos_token", "unk_token")}

    def encode(prompt):
        rendered = template.render(messages=[{"role": "user", "content": prompt}],
                                   add_generation_prompt=True, **special)
        if (type(rendered) is not str
                or not 1 <= len(rendered.encode("utf-8")) <= vllm.GENERAL_MAX_RENDERED_BYTES):
            raise PreflightError("preflight_fit_denied")
        ids = tokenizer.encode(rendered, add_special_tokens=False).ids
        if (type(ids) is not list or not ids
                or any(type(n) is not int or not 0 <= n < vllm.VOCAB_SIZE for n in ids)):
            raise PreflightError("preflight_runtime_denied")
        return tuple(ids)

    # Independent pinned reference previously measured in ADR-069. Reject
    # implementation/template drift instead of trusting a generic count.
    if encode(vllm.PRIVATE_CANARY) != vllm.PRIVATE_CANARY_IDS:
        raise PreflightError("preflight_runtime_denied")
    return encode


def preflight(intent, raw, *, tokenizer_json: bytes, tokenizer_config: bytes) -> PreflightResult:
    """Evaluate exact native prompt fit locally; never authorize its egress.

    The report is private observational material, deliberately not a public
    MeterReport or TrustedInputBound. Current authority, data classification,
    scope/agent, destination and consent are not assessed by this function.
    """
    try:
        prepared = prepare_request(intent, raw)
        request = parse_request(raw)
        if vllm.selected_profile(intent, prepared.route_id) != "vllm_general_preflight":
            return PreflightResult("preflight_request_denied")
    except (ValueError, TypeError, RecursionError):
        return PreflightResult("preflight_request_denied")
    try:
        encode = _encoder(tokenizer_json, tokenizer_config)
        ids = encode(request.prompt)
        if len(ids) + request.max_output_tokens > vllm.CONTEXT_TOKENS:
            return PreflightResult("preflight_fit_denied")
        return PreflightResult("preflight_fit", NativePreflight(
            prepared.approval_binding, prepared.route_id, prepared.request_sha256,
            prepared.body_sha256, vllm.GENERAL_METER_REVIEW, ids, request.max_output_tokens))
    except PreflightError as exc:
        # Never serialize an exception from the native runtime or template.
        fixed = ("preflight_artifact_denied", "preflight_runtime_unavailable",
                 "preflight_runtime_denied", "preflight_fit_denied")
        return PreflightResult(str(exc) if str(exc) in fixed else "preflight_runtime_denied")
    except Exception:
        return PreflightResult("preflight_runtime_denied")


def _report_shape(report):
    # Evidence projection is structural only, never a signature or persisted
    # authority check. Do not describe a report-less result as a fit.
    return (type(report) is NativePreflight
            and all(type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v)
                    and v != "0"*64 for v in (report.approval_binding,
                        report.request_sha256, report.body_sha256))
            and type(report.route_id) is str
            and re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", report.route_id)
            and report.meter_review_sha256 == vllm.GENERAL_METER_REVIEW
            and type(report.prompt_token_ids) is tuple and report.prompt_token_ids
            and all(type(n) is int and 0 <= n < vllm.VOCAB_SIZE for n in report.prompt_token_ids)
            and type(report.max_output_tokens) is int
            and 1 <= report.max_output_tokens <= vllm.MAX_GENERATED_TOKENS
            and len(report.prompt_token_ids) + report.max_output_tokens <= vllm.CONTEXT_TOKENS)


def preflight_evidence(result):
    outcome = (result.outcome if type(result) is PreflightResult and type(result.outcome) is str
               and result.outcome in ("preflight_fit", "preflight_fit_denied",
                    "preflight_request_denied", "preflight_artifact_denied",
                    "preflight_runtime_unavailable", "preflight_runtime_denied")
               else "preflight_request_denied")
    if outcome == "preflight_fit" and not _report_shape(result.report):
        outcome = "preflight_request_denied"
    return {"schema_version": 1, "event": "real_model_native_preflight", "outcome": outcome,
            "egress_consent": "not_assessed", "budget_state": "not_assessed",
            "dispatch_state": "not_assessed", "qualification": "not_assessed"}
