"""The C-01 OCR digests: known answers, an independent recomputation, bounds."""

import hashlib
import importlib
import json
import sys
from importlib import resources
from typing import cast

import ocr_digests_gen
import pytest
from pydantic import JsonValue

from ai_sdk_m8.schemas import (
    OCR_RESULT_MAX_DEPTH,
    OcrOptions,
    OcrResult,
    ocr_options_hash,
    ocr_result_sha256,
)
from ai_sdk_m8.signed import MAX_DEPTH, MalformedSignedObjectError, canonicalize
from ai_sdk_m8.testing import OCR_DIGESTS_RESOURCE, load_ocr_digest_vectors

VECTORS = load_ocr_digest_vectors()


def _cases(section: str) -> list[dict[str, JsonValue]]:
    cases = VECTORS[section]
    assert isinstance(cases, list)
    return [cast(dict[str, JsonValue], case) for case in cases]


def _independent(body: JsonValue) -> str:
    # Every key is ASCII and every number an integer, so sorted compact
    # json.dumps is RFC 8785 here — a second encoder, not the SDK's.
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_shipped_file_is_reproducible() -> None:
    shipped = resources.files("ai_sdk_m8.testing").joinpath(OCR_DIGESTS_RESOURCE)
    assert shipped.read_text("utf-8") == ocr_digests_gen.build()


def test_the_plan_s_required_cases_are_present() -> None:
    names = {case["name"] for case in _cases("ocr_options_hash")}
    assert {"no_pages", "pages_0_2"} <= names
    assert _cases("ocr_result_sha256")


@pytest.mark.parametrize("case", _cases("ocr_options_hash"), ids=lambda c: c["name"])
def test_options_hash_known_answer(case: dict[str, JsonValue]) -> None:
    options = OcrOptions.model_validate(case["options"])
    assert canonicalize(options.model_dump(mode="json")).decode() == case["jcs"]
    assert ocr_options_hash(options) == case["sha256"]
    assert _independent(case["options"]) == case["sha256"]
    assert hashlib.sha256(str(case["jcs"]).encode()).hexdigest() == case["sha256"]


@pytest.mark.parametrize("case", _cases("ocr_result_sha256"), ids=lambda c: c["name"])
def test_result_sha256_known_answer(case: dict[str, JsonValue]) -> None:
    result = OcrResult.model_validate(case["result"])
    assert ocr_result_sha256(result) == case["sha256"]
    assert _independent(case["result"]) == case["sha256"]
    assert hashlib.sha256(str(case["jcs"]).encode()).hexdigest() == case["sha256"]


def test_no_page_named_hashes_explicit_null() -> None:
    expected = hashlib.sha256(b'{"pages":null}').hexdigest()
    assert ocr_options_hash(OcrOptions()) == expected
    assert ocr_options_hash(OcrOptions(pages=None)) == expected


def test_pages_are_zero_based_and_order_matters() -> None:
    assert ocr_options_hash(OcrOptions(pages=(0, 2))) == (
        hashlib.sha256(b'{"pages":[0,2]}').hexdigest()
    )
    assert ocr_options_hash(OcrOptions(pages=(0, 2))) != ocr_options_hash(
        OcrOptions(pages=(1, 3))
    )


def test_digests_are_lower_case_hex() -> None:
    for digest in (
        ocr_options_hash(OcrOptions()),
        ocr_result_sha256(
            OcrResult.model_validate(_cases("ocr_result_sha256")[0]["result"])
        ),
    ):
        assert len(digest) == 64
        assert digest == digest.lower()
        int(digest, 16)


def test_result_nests_beyond_the_signed_payload_cap() -> None:
    body = _cases("ocr_result_sha256")[-1]["result"]
    with pytest.raises(MalformedSignedObjectError, match="nesting too deep"):
        canonicalize(body)
    assert canonicalize(body, max_depth=OCR_RESULT_MAX_DEPTH)


def test_canonicalize_max_depth_bounds_and_default() -> None:
    nested: object = 1
    for _ in range(MAX_DEPTH):
        nested = [nested]
    assert canonicalize(nested) == b"[[[[1]]]]"
    with pytest.raises(MalformedSignedObjectError):
        canonicalize([nested])
    assert canonicalize([nested], max_depth=MAX_DEPTH + 1) == b"[[[[[1]]]]]"
    assert canonicalize(1, max_depth=0) == b"1"
    with pytest.raises(MalformedSignedObjectError):
        canonicalize({}, max_depth=0)
    with pytest.raises(ValueError, match="max_depth"):
        canonicalize(1, max_depth=-1)


def test_digests_need_no_prior_import_of_signed() -> None:
    saved = {k: v for k, v in sys.modules.items() if k.split(".")[0] == "ai_sdk_m8"}
    try:
        for name in saved:
            del sys.modules[name]
        schemas = importlib.import_module("ai_sdk_m8.schemas")
        assert schemas.ocr_options_hash(schemas.OcrOptions()) == (
            hashlib.sha256(b'{"pages":null}').hexdigest()
        )
        for name in [k for k in sys.modules if k.split(".")[0] == "ai_sdk_m8"]:
            del sys.modules[name]
        importlib.import_module("ai_sdk_m8.signed")
        assert importlib.import_module("ai_sdk_m8.schemas").ocr_result_sha256
    finally:
        for name in [k for k in sys.modules if k.split(".")[0] == "ai_sdk_m8"]:
            del sys.modules[name]
        sys.modules.update(saved)
