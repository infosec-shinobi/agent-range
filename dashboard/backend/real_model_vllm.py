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

# The private profile is deliberately a closed, synthetic canary, not
# general remote prompt handling. This sequence was independently generated
# from the pinned tokenizer/template (ADR-069); no new tokenizer dependency.
PRIVATE_CANARY = "Hello"
PRIVATE_CANARY_IDS = (529, 29989, 1792, 29989, 29958, 13, 10994, 2, 29871, 13,
                      29966, 29989, 465, 22137, 29989, 29958, 13)
PRIVATE_MAX_BODY_BYTES = 512
PRIVATE_MAX_WIRE_BYTES = 8192
_PRIVATE_NETWORKS = tuple(ipaddress.ip_network(n) for n in
    ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"))
PRIVATE_DEPLOYMENT_RULE = (*_DEPLOYMENT_RULE[:-1],
    "bearer_tls_literal_private_or_loopback_leaf_pin",
    "owner_reviewed_immutable_artifacts_and_serving_config",
    "no_remote_code_dynamic_loading_prompt_logging_or_retention",
    "no_unapproved_egress_or_hidden_services",
    "authorized_fixed_synthetic_canary_only")
PRIVATE_CONFIG_REVIEW = _digest("deployment-config", PRIVATE_DEPLOYMENT_RULE)
PRIVATE_METER_REVIEW = _digest("private-meter", (VLLM_METER_REVIEW,
    PRIVATE_CONFIG_REVIEW, PRIVATE_CANARY, PRIVATE_CANARY_IDS,
    PRIVATE_MAX_BODY_BYTES, PRIVATE_MAX_WIRE_BYTES))
PRIVATE_PRICING_REVIEW = _digest("private-pricing", (VLLM_MODEL, PRIVATE_METER_REVIEW, (0, 0, 0, 1)))


# General prompt preflight is a separate profile. Its observational
# report does not itself authorize any effect; only the explicit v12
# consent, debit, sealed key and joined claim can authorize execution.
GENERAL_MAX_PROMPT_BYTES = 4096
GENERAL_MAX_BODY_BYTES = 8192
GENERAL_MAX_RENDERED_BYTES = 16384
GENERAL_MAX_TOKENIZER_BYTES = 8 * 1024 * 1024
GENERAL_MAX_CONFIG_BYTES = 65536
GENERAL_RUNTIME = (("tokenizers", "0.22.1"), ("Jinja2", "3.1.6"))
GENERAL_PREFLIGHT_RULE = (
    "verified_local_tokenizer_json_and_config_bytes_only",
    "pinned_native_chat_template_single_user_with_generation_prompt",
    "encode_without_extra_special_tokens_no_padding_no_truncation",
    "independent_hello_token_id_self_check",
    "exact_framed_input_plus_full_requested_output_must_fit",
    "no_data_egress_or_dispatch_authority",
)
GENERAL_METER_REVIEW = _digest("general-preflight-meter", (
    VLLM_METER_REVIEW, PRIVATE_CONFIG_REVIEW, GENERAL_RUNTIME,
    GENERAL_PREFLIGHT_RULE, GENERAL_MAX_PROMPT_BYTES, GENERAL_MAX_BODY_BYTES,
    GENERAL_MAX_RENDERED_BYTES, GENERAL_MAX_TOKENIZER_BYTES, GENERAL_MAX_CONFIG_BYTES,
    PRIVATE_CANARY_IDS))
GENERAL_PRICING_REVIEW = _digest("general-preflight-pricing", (
    VLLM_MODEL, GENERAL_METER_REVIEW, (0, 0, 0, 1)))
# Distinct deployment review: the old canary config does not consent to
# general data. A wire ceiling is reviewed now and enforced at the later
# execution join, never by the observational preflight itself.
GENERAL_MAX_WIRE_BYTES = 16384
GENERAL_DEPLOYMENT_CONFIG_REVIEW = _digest("general-deployment-config", (
    *PRIVATE_DEPLOYMENT_RULE[:-1], GENERAL_METER_REVIEW,
    "owner_reviewed_general_data_and_exact_request_consent",
    "local_native_preflight_runtime_provenance_and_deployed_id_correlation",
    GENERAL_MAX_WIRE_BYTES))



class VllmReviewError(ValueError):
    """Fixed sanitized diagnostic, never contains raw peer data."""


def selected_profile(intent, route_id):
    # Caller has already validated the intent. Reserve every profile
    # identifier so partial or mixed reviews cannot downgrade the codec.
    route = next((r for r in intent.config.routes if r.route_id == route_id), None)
    review = next((r for r in intent.reviews if r.route_id == route_id), None)
    if route is None or review is None:
        raise VllmReviewError("protocol_meter_denied")
    claims = (review.meter_review_sha256, review.pricing_review_sha256)
    local = (VLLM_METER_REVIEW, VLLM_PRICING_REVIEW)
    private = (PRIVATE_METER_REVIEW, PRIVATE_PRICING_REVIEW)
    general = (GENERAL_METER_REVIEW, GENERAL_PRICING_REVIEW)
    if route.model != VLLM_MODEL and not (claims[0] in (local[0], private[0], general[0])
                                           or claims[1] in (local[1], private[1], general[1])):
        return None
    try:
        endpoint = urlsplit(route.endpoint)
        literal = ipaddress.ip_address(endpoint.hostname)
        eligible = (endpoint.scheme == "https" and endpoint.path == "/v1"
                    and "%" not in endpoint.hostname and str(literal) == endpoint.hostname
                    and (literal.is_loopback or (claims in (private, general) and
                         any(literal in n for n in _PRIVATE_NETWORKS))))
    except (ValueError, TypeError):
        eligible = False
    if (route.model != VLLM_MODEL or claims not in (local, private, general)
            or route.upstream != "self_hosted" or not eligible
            or route.allow_real_calls is not True or not route.credential_ref
            or review.authentication != "bearer" or review.protocol != "openai_chat_completions_v1"
            or review.pricing != VLLM_PRICING or route.limits.max_cost_cents != 0
            or route.limits.max_input_tokens != CONTEXT_TOKENS
            or not 1 <= route.limits.max_output_tokens <= MAX_GENERATED_TOKENS):
        raise VllmReviewError("protocol_meter_denied")
    return "vllm_general_preflight" if claims == general else "vllm_private" if claims == private else "vllm"


def selected(intent, route_id):
    return selected_profile(intent, route_id) is not None


def private_candidate(intent, route_id):
    # For standalone paths, any reserved private ID requires the joined
    # deployment boundary, even on a malformed partial selection.
    review = next((r for r in intent.reviews if r.route_id == route_id), None)
    return review is not None and (review.meter_review_sha256 == PRIVATE_METER_REVIEW
                                   or review.pricing_review_sha256 == PRIVATE_PRICING_REVIEW)



def general_candidate(intent, route_id):
    """Reserve even partial identifiers so no legacy effect path can downgrade."""
    review = next((r for r in intent.reviews if r.route_id == route_id), None)
    return review is not None and (review.meter_review_sha256 == GENERAL_METER_REVIEW
                                   or review.pricing_review_sha256 == GENERAL_PRICING_REVIEW)


def check_general_prompt(prompt, body):
    if (type(prompt) is not str or not 1 <= len(prompt.encode("utf-8")) <= GENERAL_MAX_PROMPT_BYTES
            or not 1 <= len(body) <= GENERAL_MAX_BODY_BYTES):
        raise VllmReviewError("protocol_request_denied")


def check_private_canary(prompt, output_tokens, body):
    # Exact decoded prompt (not a prefix/truncated string), fixed body
    # length and pre-reviewed native prompt token IDs including framing.
    if (prompt != PRIVATE_CANARY or len(PRIVATE_CANARY_IDS) + output_tokens > CONTEXT_TOKENS
            or not 1 <= len(body) <= PRIVATE_MAX_BODY_BYTES):
        raise VllmReviewError("protocol_request_denied")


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


def normalize_response(obj, *, private=False, expected_prompt_ids=None):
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
                 or counted_in + counted_out > CONTEXT_TOKENS
                 or (private and tuple(obj["prompt_token_ids"]) != PRIVATE_CANARY_IDS)
                 or (expected_prompt_ids is not None
                     and tuple(obj["prompt_token_ids"]) != expected_prompt_ids))
    i, o = max(i, counted_in), max(o, counted_out)
    return ({"id": obj["id"], "object": obj["object"], "created": obj["created"],
             "model": obj["model"], "choices": [{"index": choice["index"],
                 "finish_reason": choice["finish_reason"], "message":
                     {"role": message["role"], "content": message["content"]}}],
             "usage": {"prompt_tokens": i, "completion_tokens": o, "total_tokens": i + o}},
            uncertain)
