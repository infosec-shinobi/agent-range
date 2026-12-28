"""H04.4d2b2b1: source-pinned vLLM/TinyLlama controlled candidate.

The bound is the reviewed hard context capacity, not a byte estimate or
an assertion of exact local tokenization. The private codec counts returned
token IDs independently of the usage fields. The peer remains trusted for
its actual deployed revision and inference; there is no remote qualification.
"""
import hashlib
import ipaddress
import json
from urllib.parse import urlsplit

from dashboard.backend.real_model_contract import Pricing

VLLM_MODEL = "agent-range-vllm-tinyllama-v1"
VLLM_RELEASE = "v0.36.0"
VLLM_REVISION = "770a0d5eab903ce8c34f7fd24334cb190dabae94"
TINYLLAMA_REPOSITORY = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
TINYLLAMA_REVISION = "fe8a4ea1ffedaf415f4da2f062534de366a451e6"
CONTEXT_TOKENS = 2048
MAX_GENERATED_TOKENS = 512
VOCAB_SIZE = 32000
VLLM_PRICING = Pricing(0, 0, 0, 1)

# Immutable reviewed artifact identities; these are not an attestation that a
# remote deployment is actually running the specified artifacts.
MODEL_ARTIFACTS = (
    ("config.json", "486bedda3a6988332e60d9638a09ca4b260d34ebcf1b19e22cf3b140b63d8fe9"),
    ("tokenizer_config.json", "7b41ba7d0eb91e77914ca3dafde559ea3e19878769b7e68409e89bed5222e77a"),
    ("generation_config.json", "18046d04f5bd8b4998095ecabdd17a1bf0053d9acdccead4a05be4a3575f3c5c"),
    ("tokenizer.json", "bcd04f0eadf90287bd26e1a183ac487d8a141b09b06aecb7725bbdd343640f2e"),
    ("tokenizer.model", "9e556afd44213b6bd1be2b850ebbbd98f5481437a8021afaf58ee7fb1818d347"),
)
SOURCE_ARTIFACTS = (
    ("vllm/entrypoints/openai/chat_completion/protocol.py", "55167d156f6f9e3145e0c9466245c56c8eef1d099ba583d50960563eb878a3e0"),
    ("vllm/entrypoints/openai/chat_completion/serving.py", "5c0fb57c4feaa15f7163b28b17438acd044ef0c2208624bb44978f507a1ba96b"),
    ("vllm/entrypoints/serve/utils/api_utils.py", "c8acce5858274267fdc24156ca686de11b4693f94b9e5351e8d9d903f42f71cd"),
    ("vllm/entrypoints/serve/engine/protocol.py", "1939afd36c9544535ad1e592e32ae376c4e9b980b0d78f7d75ce70bc22d5d7b2"),
    ("vllm/renderers/params.py", "00209dd7111786e38087245fca8c003d1889d59f08921780fc1c3e44a8de29f6"),
)
_DEPLOYMENT_RULE = (
    "single_decoder_only_text_model", "hard_max_model_len_2048",
    "pinned_model_and_tokenizer_revision", "model_native_chat_template",
    "no_template_overrides_or_truncation", "generation_config_vllm",
    "no_adapters_tools_reasoning_speculation_or_multimodal",
    "one_nonstreaming_completion", "return_prompt_and_completion_ids",
    "no_billed_api_fee_owner_operated_only", "bearer_tls_literal_loopback_only",
)


def _digest(kind, value):
    raw = json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return hashlib.sha256(b"agent-range-vllm-review-v1\0" + kind.encode("ascii")
                          + b"\0" + raw).hexdigest()


VLLM_METER_REVIEW = _digest("meter", (VLLM_MODEL, VLLM_RELEASE, VLLM_REVISION,
    TINYLLAMA_REPOSITORY, TINYLLAMA_REVISION, MODEL_ARTIFACTS, SOURCE_ARTIFACTS,
    CONTEXT_TOKENS, MAX_GENERATED_TOKENS, VOCAB_SIZE, _DEPLOYMENT_RULE))
VLLM_PRICING_REVIEW = _digest("pricing", (VLLM_MODEL, VLLM_METER_REVIEW, (0, 0, 0, 1)))


class VllmReviewError(ValueError):
    """Fixed sanitized diagnostic, never contains raw peer data."""


def selected(intent, route_id):
    # Caller has already validated the intent. Reserve every profile
    # identifier to prevent selecting just one or downgrading the codec.
    route = next((r for r in intent.config.routes if r.route_id == route_id), None)
    review = next((r for r in intent.reviews if r.route_id == route_id), None)
    if route is None or review is None:
        raise VllmReviewError("protocol_meter_denied")
    claims = (route.model == VLLM_MODEL, review.meter_review_sha256 == VLLM_METER_REVIEW,
              review.pricing_review_sha256 == VLLM_PRICING_REVIEW)
    if not any(claims):
        return False
    try:
        endpoint = urlsplit(route.endpoint)
        literal = ipaddress.ip_address(endpoint.hostname)
        local_tls = (literal.is_loopback and endpoint.scheme == "https"
                     and endpoint.path == "/v1")
    except (ValueError, TypeError):
        local_tls = False
    if (not all(claims) or route.upstream != "self_hosted" or not local_tls
            or route.allow_real_calls is not True or not route.credential_ref
            or review.authentication != "bearer" or review.protocol != "openai_chat_completions_v1"
            or review.pricing != VLLM_PRICING or route.limits.max_cost_cents != 0
            or route.limits.max_input_tokens != CONTEXT_TOKENS
            or not 1 <= route.limits.max_output_tokens <= MAX_GENERATED_TOKENS):
        raise VllmReviewError("protocol_meter_denied")
    return True


def request_body(model, prompt, max_output_tokens):
    if type(max_output_tokens) is not int or not 1 <= max_output_tokens <= MAX_GENERATED_TOKENS:
        raise VllmReviewError("protocol_request_denied")
    return {"model": model, "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": max_output_tokens, "stream": False, "n": 1,
            "add_generation_prompt": True, "add_special_tokens": False,
            "continue_final_message": False, "echo": False, "return_token_ids": True,
            "return_prompt_text": False, "include_reasoning": True}


def _shape(obj, required, optional=()):
    if type(obj) is not dict or not set(required) <= set(obj) <= set(required) | set(optional):
        raise VllmReviewError("protocol_response_denied")


def _null_fields(obj, fields):
    if any(obj.get(field) is not None for field in fields):
        raise VllmReviewError("protocol_response_denied")


def _ids(value, *, nonempty=False):
    if (type(value) is not list or (nonempty and not value)
            or any(type(x) is not int or not 0 <= x < VOCAB_SIZE for x in value)):
        raise VllmReviewError("protocol_response_denied")
    return len(value)


def normalize_response(obj):
    """Validate vLLM-specific fields, then project the strict shared envelope.

    Count token-ID array lengths independently of the usage fields. On a
    structurally valid mismatch retain the componentwise maximum for an
    over-bound incident; an in-bound mismatch or context violation withholds
    text and retains the reservation. This is cross-field corroboration,
    not proof a dishonest peer actually generated those token IDs.
    """
    null_top = ("service_tier", "prompt_logprobs", "prompt_text", "kv_transfer_params",
                "ec_transfer_params", "metrics")
    _shape(obj, ("id", "object", "created", "model", "choices", "usage", "prompt_token_ids"),
           (*null_top, "system_fingerprint"))
    _null_fields(obj, null_top)
    fingerprint = obj.get("system_fingerprint")
    if fingerprint is not None and (type(fingerprint) is not str or len(fingerprint) > 128
                                     or not fingerprint.isascii()):
        raise VllmReviewError("protocol_response_denied")
    if type(obj["choices"]) is not list or len(obj["choices"]) != 1:
        raise VllmReviewError("protocol_response_denied")
    choice = obj["choices"][0]
    _shape(choice, ("index", "finish_reason", "message", "token_ids"),
           ("logprobs", "stop_reason", "routed_experts", "weight_versions"))
    _null_fields(choice, ("logprobs", "routed_experts", "weight_versions"))
    stop = choice.get("stop_reason")
    if stop is not None and (type(stop) is not int or stop != 2 or choice["finish_reason"] != "stop"):
        raise VllmReviewError("protocol_response_denied")
    message = choice["message"]
    _shape(message, ("role", "content"),
           ("refusal", "annotations", "audio", "function_call", "tool_calls", "reasoning"))
    _null_fields(message, ("refusal", "annotations", "audio", "function_call", "reasoning"))
    if "tool_calls" in message and message["tool_calls"] != []:
        raise VllmReviewError("protocol_response_denied")
    # Reject a nonempty text with zero output tokens; EOS may legitimately
    # be counted even when no visible text is returned.
    counted_in = _ids(obj["prompt_token_ids"], nonempty=True)
    counted_out = _ids(choice["token_ids"])
    if not counted_out and message["content"] != "":
        raise VllmReviewError("protocol_response_denied")
    usage = obj["usage"]
    _shape(usage, ("prompt_tokens", "completion_tokens", "total_tokens"),
           ("prompt_tokens_details", "completion_tokens_details"))
    _null_fields(usage, ("prompt_tokens_details",))
    details = usage.get("completion_tokens_details")
    if details is not None and (type(details) is not dict or set(details) != {"reasoning_tokens"}
                                or type(details["reasoning_tokens"]) is not int
                                or details["reasoning_tokens"] != 0):
        raise VllmReviewError("protocol_response_denied")
    i, o, total = (usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
    if (any(type(n) is not int for n in (i, o, total)) or i < 1 or o < 0 or total != i + o):
        raise VllmReviewError("protocol_response_denied")
    uncertain = ((i, o) != (counted_in, counted_out) or i + o > CONTEXT_TOKENS
                 or counted_in + counted_out > CONTEXT_TOKENS)
    i, o = max(i, counted_in), max(o, counted_out)
    return ({"id": obj["id"], "object": obj["object"], "created": obj["created"],
             "model": obj["model"], "choices": [{"index": choice["index"],
                 "finish_reason": choice["finish_reason"], "message":
                     {"role": message["role"], "content": message["content"]}}],
             "usage": {"prompt_tokens": i, "completion_tokens": o, "total_tokens": i + o}},
            uncertain)
