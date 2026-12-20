# ai-sdk-m8

[![CI/CD](https://github.com/mano8/ai-sdk-m8/actions/workflows/CI.yaml/badge.svg?branch=main)](https://github.com/mano8/ai-sdk-m8/actions/workflows/CI.yaml)
[![PyPI version](https://img.shields.io/pypi/v/ai-sdk-m8)](https://pypi.org/project/ai-sdk-m8/)
[![Python](https://img.shields.io/pypi/pyversions/ai-sdk-m8)](https://pypi.org/project/ai-sdk-m8/)
[![PyPI Downloads](https://static.pepy.tech/personalized-badge/ai-sdk-m8?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads)](https://pepy.tech/projects/ai-sdk-m8)
[![Codacy Badge](https://app.codacy.com/project/badge/Grade/f0bc87e8af77470e88873a2f0d26b4bd)](https://app.codacy.com/gh/mano8/ai-sdk-m8/dashboard?utm_source=gh&utm_medium=referral&utm_content=&utm_campaign=Badge_grade)
[![codecov](https://codecov.io/gh/mano8/ai-sdk-m8/graph/badge.svg?token=M2S85V6WDF)](https://codecov.io/gh/mano8/ai-sdk-m8)

Typed client SDK for the m8 AI gateway (`ai-gateway-m8`) and the single
implementation of the Ed25519 signed-object rule with its job-context
primitive.

> Status: pre-release (`0.3.1`). The gateway schemas, the C-01 OCR digest
> helpers, header names, the signed-object rule, the job-context primitive
> and the sync and async clients are in place.

## Schemas

`ai_sdk_m8.schemas` holds the gateway's request, result and error models:
frozen Pydantic v2 models that refuse unknown fields, NaN and infinity, and
perform no I/O at import.

- `Capability`, `DataClass`, `ProviderBoundary`, `IdentityAssurance`.
- `ProfilePublic` — a profile as readers see it, never credentials or
  `base_url`.
- `OcrRequest` / `OcrSpoolResult` / `OcrResult` / `OcrResponse`,
  `EmbedRequest` / `EmbedResult` / `EmbedResponse`,
  `RerankRequest` / `RerankResult` / `RerankResponse`,
  `StructuredOutputRequest` / `StructuredOutputResult` /
  `StructuredOutputResponse`.
- `ExecutionReceipt` — admission `units`, provider-reported usage, the
  resolved model identity and, for OCR only, the signed provenance
  `receipt`.
- `AiError` (closed `AiErrorCode`, opaque `request_id`, provider status class,
  bounded `provider_metadata`) and the `AiGatewayError` exception.

`OcrResult` is float-free (integer pixels, integer basis points), so its
canonical JSON is defined under the integer-only rule that the provenance
receipt's `result_sha256` covers.

The two OCR digests are defined here once (C-01), and the gateway and every
consumer that recomputes them call these functions. Neither needs the
`jobcontext` extra:

- `ocr_options_hash(options: OcrOptions) -> str` is
  `SHA-256(JCS(OcrOptions))`, lower-case hex. The closed model is hashed
  whole, so `OcrOptions()` hashes `{"pages":null}`, and `pages` stays
  zero-based. It is the job context's signed `ocr_options_hash`, which the
  gateway checks the `options` part against.
- `ocr_result_sha256(result: OcrResult) -> str` is
  `SHA-256(JCS(OcrResult))`, lower-case hex, over the exact body the
  response returns. It is the signed OCR receipt's `result_sha256`.

```python
from ai_sdk_m8.schemas import OcrOptions, ocr_options_hash, ocr_result_sha256

expected = ocr_options_hash(OcrOptions(pages=(0, 2)))  # attested pages 1 and 3
assert ocr_result_sha256(response.result) == receipt.result_sha256
```

`ai_sdk_m8.testing.load_ocr_digest_vectors()` returns their known-answer
vectors: each case gives the model's JSON, the exact JCS text and the digest.

`ai_sdk_m8.headers` names the wire headers: `INTERNAL_CLIENT_HEADER`,
`INTERNAL_TOKEN_HEADER` (the fleet's service-client names) and
`JOB_CONTEXT_HEADER`.

## Clients

`ai_sdk_m8.client` holds `AiGatewayClient` (sync) and `AsyncAiGatewayClient`.
Configuration is explicit: a `base_url` that includes the gateway's
`API_PREFIX`, an auth strategy, and optionally your own `httpx` client.
Nothing is read from the environment, and a client the SDK builds itself
ignores proxy variables.

- `ServiceClient(client_id, secret)` authenticates a service on the
  execution routes and on `profiles:read`. It is the client's identity.
- `BearerJwt(token)` authenticates a user on the management routes
  (`client.admin`). Execution routes never accept it.
- A **job context is never client state.** Every execution method takes a
  required keyword `job_context` for that one call, sends it once and keeps
  no reference to it. A call without one is a type error and a `ValueError`.

```python
from ai_sdk_m8.client import AiGatewayClient, ServiceClient
from ai_sdk_m8.jobcontext import JobContextToken
from ai_sdk_m8.schemas import EmbedRequest, OcrRequest

with AiGatewayClient(
    "http://ai-gateway:8000/ai", ServiceClient("media-service", secret)
) as gateway:
    answer = gateway.embed(
        EmbedRequest(profile_key="embed.default", inputs=("text",)),
        job_context=JobContextToken(token),
    )
    # OCR is two-phase: spool under a `spool` context, then dispatch the
    # spool under a fresh `dispatch` context.
    with open(path, "rb") as document:
        spool = gateway.ocr_spool(
            document, OcrRequest(profile_key="ocr"), job_context=spool_token
        )
    result = gateway.ocr_dispatch(spool.spool_id, job_context=dispatch_token)
```

`ocr_spool` streams the file as a two-part multipart body (`options`, then
`document`) in bounded chunks, never as base64 and never read whole, under a
fixed file name so the original never leaves your process.

The other methods are `rerank`, `structured_output`, `list_profiles`,
`get_profile`, `meta` and `check_compatibility`. `client.admin` covers the
management routes: `providers`, `models`, `profiles`, the platform's own
`credentials` and `bindings`, `user_credentials` (the superuser's
disable/delete of a user's key), `tenant(tenant_id)` and `me` (each with
`credentials` and `bindings`). Their bodies are the models in
`ai_sdk_m8.schemas.management`. Write bodies never carry an owner, a tenant
or a scope, and update bodies send only the fields you set.

Behaviour you can rely on:

- **Redirects are refused on every request**, even when your injected
  client follows them, because `httpx` strips `Authorization` on a
  cross-origin redirect but not `X-Internal-Token` or `X-AI-Job-Context`. A
  3xx raises `AiGatewayRedirectError`.
- **Nothing is retried.**
- A gateway `AiError` answer raises `AiGatewayError` with its typed `code`.
  Any other non-2xx raises `AiGatewayHTTPError(status_code)`, and a 2xx body
  that does not match the model raises `AiGatewayResponseError`. No error
  message carries a header, a body or a secret, and `repr` of every auth
  strategy redacts its secret.
- `check_compatibility()` reads `/meta` only when you call it, and raises
  `IncompatibleGatewayError` unless the gateway names the `ai-gateway-m8`
  contract major `1` at version `MIN_GATEWAY_VERSION` (`0.2.0`) or later.
- `ai_sdk_m8.client.routes` is the route table the client builds every URL
  from. The gateway's tests check that it serves each route.

## Signed objects and job contexts

Behind the `jobcontext` extra. Importing either module needs no extra; using
a key without it raises `MissingExtraError`.

`ai_sdk_m8.signed` is the one implementation of the signed-object rule that
job contexts, OCR execution receipts and sandbox attestations share:

- signed bytes are `UTF-8(domain_tag) || 0x00 || JCS(payload)`, signed with
  Ed25519. JCS is RFC 8785 restricted to integers;
- the verifier names the one `Domain` it expects. A receipt or attestation
  presented as a job context fails, and so does every other pairing;
- the compact form is `b64url(JCS(payload)) "." b64url(sig)` (headers and
  receipts). The structured form is `{record, kid, sig}` (attestations);
- parsing runs before any trust is placed in the object. It checks:
  - the size cap: 4 KiB for contexts and receipts, 32 KiB for attestations;
  - strict unpadded base64url;
  - JSON without duplicate keys, floats, integers beyond ±(2⁵³−1), lone
    surrogates or nesting deeper than 4;
  - that the payload is byte-identical to its re-canonicalised form.

  `canonicalize(value, *, max_depth=MAX_DEPTH)` takes a deeper bound only
  for digests over bodies that are already validated, such as `OcrResult`;
  the encoding is the same at every depth;

  The signature is checked next, and the closed payload model last;
- `kid` is the unpadded base64url of the first 16 bytes of SHA-256 over the
  raw 32-byte public key.

```python
from ai_sdk_m8.signed import Domain, sign_object, verify_object

token = sign_object(payload, domain=Domain.OCR_RECEIPT, seed=seed)
receipt = verify_object(
    token, domain=Domain.OCR_RECEIPT, public_keys=keys, model=OcrReceiptPayload
)
```

`ai_sdk_m8.jobcontext` builds the single-use job context on top of it:

- `JobContextPayload` is the closed claim model. `max_uses` is always 1. For
  `capability = ocr`, `phase` and the input claims are mandatory, and
  `spool_id` is present exactly in the `dispatch` phase;
- `sign(payload, *, seed)` returns a `JobContextToken`, a `str` whose `repr`
  redacts the signature;
- `verify(token, *, public_keys, aud, now, max_ttl, skew)` checks the rule,
  the model, `aud`, the clock and the TTL caps. `iat` and `nbf` may lead
  `now` by `skew`; `exp` gets no leeway; a `dispatch` context is capped at
  30 s by default. A refusal raises `ContextInvalidError` or
  `ContextExpiredError`, whose `code` is the gateway's error code and whose
  message never contains the token. The gateway still checks the issuer,
  the presenter, the scopes and the request binding, and redeems `jti`;
- `OcrReceiptPayload` is the gateway's signed OCR provenance receipt.

Generate a key with:

```bash
python -m ai_sdk_m8.jobcontext keygen --out ./job-context.seed
```

This creates the file with mode `0600` and never overwrites an existing
one. It holds the raw 32-byte seed. The command prints `kid=` and
`public_key=` (unpadded base64url) and never prints the seed.

`load_seed_file(path)` reads it back, and refuses any file that a deployment
must not use as a seed. It opens with `O_NOFOLLOW`, so a symbolic link is
refused, then checks the open descriptor: anything but a regular file (a
FIFO, a directory, a device) is refused, and so is any group or other
permission bit. Only then does it read, and the file must hold exactly 32
bytes. Each refusal raises `SeedFileError`, a `ValueError` whose message
names the rule and never contains the file's bytes.

Deploy a seed with mode `0400`, owned by the uid of the process that reads
it. `0600` is accepted too, so the file `keygen` writes loads as is.

`ai_sdk_m8.testing.load_vectors()` returns the shipped known-answer vectors
for all three domains: the valid objects and an invalid case for each
refusal stage. Consumers test against the installed package. The vector
seeds are public test values.

## Install

```bash
pip install ai-sdk-m8
# signing and verification of job contexts
pip install "ai-sdk-m8[jobcontext]"
```

Core dependencies are limited to Pydantic v2 and `httpx`; `cryptography` is
only installed with the `jobcontext` extra, and the core package imports
without it. The SDK holds no provider
credentials and reads no environment variables.

## Development

```bash
pip install -e ".[dev,jobcontext]"
ruff format --check . && ruff check .
mypy ai_sdk_m8
bandit -r ai_sdk_m8 --severity-level medium
pytest --cov-fail-under=100
```

## License

MIT — see [LICENSE](LICENSE).
