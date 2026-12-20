# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.2] - 2026-12-20

### Security

- `ai_sdk_m8.signed.load_seed_file` refuses a seed file a deployment must not
  use. It opens with `O_NOFOLLOW`, so a symbolic link is refused, and checks
  the open descriptor with `fstat`: anything but a regular file (a FIFO, a
  directory, a device) and any group or other permission bit are refused
  before a byte is read. The file must still hold exactly 32 bytes. Before,
  only the length was checked.

### Added

- `ai_sdk_m8.signed.SeedFileError`, a `ValueError` raised for every seed-file
  refusal. Its message names the rule and never carries the file's bytes, so
  callers that caught `ValueError` keep working.

### Changed

- README: `load_seed_file`'s checks, and the deployment form of a seed file:
  mode `0400`, owned by the uid that reads it (`0600`, as `keygen` writes it,
  is accepted).

## [0.3.1] - 2026-12-06

### Changed

- `pyproject.toml` declares `license = "MIT"` and `license-files = ["LICENSE"]`
  (PEP 639) and drops the `License ::` classifier, so the wheel's `METADATA`
  carries `License-Expression: MIT`.
- The release workflow's `sbom` job scans the built wheel installed with the
  `jobcontext` extra, not the checkout. The SBOM now declares `ai-sdk-m8` at
  the tag's version under `MIT` and lists the runtime closure. The job checks
  that before attaching the file, and `pypi-publish` waits for it, so a release
  whose SBOM fails the check publishes nothing to PyPI.
- README: status and CI, PyPI, coverage and quality badges.

## [0.3.0] - 2026-12-05

### Added

- `ai_sdk_m8.schemas.ocr_options_hash(options)`: the C-01 definition of
  `SHA-256(JCS(OcrOptions))`, lower-case hex, over the closed model.
  `OcrOptions()` hashes `{"pages":null}`, and `pages` stays zero-based. It is
  the job context's signed `ocr_options_hash`.
- `ai_sdk_m8.schemas.ocr_result_sha256(result)`: the C-01 definition of
  `SHA-256(JCS(OcrResult))`, lower-case hex. It is the signed OCR receipt's
  `result_sha256`.
- `ai_sdk_m8.schemas.OCR_RESULT_MAX_DEPTH` (`32`), the nesting bound of the
  result digest. It equals the gateway's provider-response depth cap.
- `ai_sdk_m8.testing.load_ocr_digest_vectors()`: known-answer vectors for
  both digests, shipped as package data (`ocr_digests.json`). Each case
  gives the model's JSON, the exact JCS text and the digest. The values
  equal what `ai-gateway-m8`'s own `options_hash` and `result_sha256` give.

### Changed

- `ai_sdk_m8.signed.canonicalize` takes a keyword-only
  `max_depth` (default `MAX_DEPTH`, `4`, unchanged). A deeper bound is only
  for digests over bodies that are already validated; the encoding is the
  same at every depth, and signed-object parsing still refuses nesting
  deeper than 4.

## [0.2.0] - 2026-10-18

### Added

- `ai_sdk_m8.schemas`: the gateway's frozen, closed Pydantic v2 models —
  capability, data-class, boundary and identity-assurance vocabularies;
  `ProfilePublic`; OCR, embedding, rerank and structured-output requests,
  results and responses; `ExecutionReceipt` with the OCR-only signed
  `receipt`; `AiError` with a closed `AiErrorCode` and bounded
  `provider_metadata`; `AiGatewayError`.
- `ai_sdk_m8.headers`: `INTERNAL_CLIENT_HEADER`, `INTERNAL_TOKEN_HEADER` and
  `JOB_CONTEXT_HEADER`, with a parity test against the fleet values.
- `ai_sdk_m8.signed` (`jobcontext` extra): the Ed25519 signed-object rule.
  It provides `sign_object`, `sign_record` and `verify_object` for the
  compact and `{record, kid, sig}` forms. The verifier supplies the domain
  tag. It enforces per-domain size caps, strict unpadded base64url,
  integer-only JCS, the duplicate-key, float, range, surrogate and depth
  refusals, and the canonical byte-compare. It also provides `kid`
  derivation, the public-key encoding and seed files.
- `ai_sdk_m8.jobcontext` (`jobcontext` extra):
  - `JobContextPayload` and `OcrReceiptPayload`;
  - `sign` / `verify`, with typed `ContextInvalidError` and
    `ContextExpiredError`;
  - `JobContextToken`, whose `repr` redacts the signature;
  - `python -m ai_sdk_m8.jobcontext keygen --out <seed-file>`.
- `ai_sdk_m8.testing.load_vectors()`: known-answer vectors for the three
  domain tags, shipped as package data.
- `ai_sdk_m8.client`: `AiGatewayClient` and `AsyncAiGatewayClient`.
  - Explicit configuration (`base_url`, auth strategy, optional `httpx`
    client), never read from the environment; an SDK-built client sets
    `trust_env=False`.
  - Auth strategies `BearerJwt` (management routes only) and
    `ServiceClient(client_id, secret)`. Both redact their secret in `repr`.
  - Execution methods `ocr_spool` (streamed two-part multipart),
    `ocr_dispatch`, `embed`, `rerank` and `structured_output`, each taking a
    required keyword `job_context` for that one call. No constructor or
    strategy accepts one, and the client keeps no reference after the call.
  - `list_profiles`, `get_profile`, `meta`, `check_compatibility`, and the
    `admin` namespace for every management route.
  - Redirects refused on every request (`AiGatewayRedirectError`), whatever
    the injected client is configured to do; no retry.
  - Errors: `AiGatewayError` for a gateway `AiError`, `AiGatewayHTTPError`,
    `AiGatewayResponseError` and `IncompatibleGatewayError`.
  - `ai_sdk_m8.client.routes`, the route table shared with the gateway's
    tests.
- `ai_sdk_m8.compatibility`: `MIN_GATEWAY_VERSION` (`0.2.0`),
  `CONTRACT_NAME`, `CONTRACT_MAJOR` and `check_gateway_meta`.
- `ai_sdk_m8.schemas.management`: the management wire models (providers,
  models, profiles and revisions, credentials, bindings, remote artifacts).
  Write bodies carry no owner, tenant or scope, secrets are `SecretStr`,
  provider header names follow the allow and deny rules, and a profile's
  `execution_config` is bounded, integer-only JSON.
- `ai_sdk_m8.schemas.meta.GatewayMeta`: the fleet `/meta` shape plus the
  gateway's reported configuration values.
- `AiErrorCode` gains the typed `503` codes `clock_skew_exceeded`,
  `capacity_exhausted` and `restore_detected`.

## [0.1.0] - 2026-10-18

### Added

- Repository scaffold: hatchling packaging, empty `ai_sdk_m8` package with
  `__version__`, ruff / mypy strict / bandit / pip-audit / pytest (100%
  coverage) CI, PyPI Trusted Publishing release workflow with an SPDX SBOM
  attached to the GitHub Release, Dependabot, Codacy and gitleaks
  configuration.
