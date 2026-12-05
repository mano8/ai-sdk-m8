"""
Known-answer vectors of the C-03 signed-object rule, shipped as package data.

Consumers test their signers and verifiers against the installed package,
never a sibling checkout:

>>> from ai_sdk_m8.testing import load_vectors
>>> vectors = load_vectors()  # doctest: +SKIP
>>> digests = load_ocr_digest_vectors()  # doctest: +SKIP

The seeds are public test values derived as SHA-256(UTF-8(``seed_label``));
they authorise nothing. The files are read on call, never at import.
"""

import json
from importlib import resources

from pydantic import JsonValue

VECTORS_RESOURCE = "vectors.json"
OCR_DIGESTS_RESOURCE = "ocr_digests.json"


def _load(resource: str) -> dict[str, JsonValue]:
    text = resources.files(__name__).joinpath(resource).read_text("utf-8")
    vectors: dict[str, JsonValue] = json.loads(text)
    return vectors


def load_vectors() -> dict[str, JsonValue]:
    """The parsed ``vectors.json`` shipped with this package."""
    return _load(VECTORS_RESOURCE)


def load_ocr_digest_vectors() -> dict[str, JsonValue]:
    """
    The parsed ``ocr_digests.json`` shipped with this package.

    Known-answer vectors of ``ocr_options_hash`` and ``ocr_result_sha256``
    (C-01): each case carries the model's JSON, the exact JCS text hashed
    and the expected lower-case hex digest.
    """
    return _load(OCR_DIGESTS_RESOURCE)


__all__ = [
    "OCR_DIGESTS_RESOURCE",
    "VECTORS_RESOURCE",
    "load_ocr_digest_vectors",
    "load_vectors",
]
