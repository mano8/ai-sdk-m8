"""
Generator of ``ai_sdk_m8/testing/ocr_digests.json``.

The C-01 known-answer vectors of ``ocr_options_hash`` and
``ocr_result_sha256``: each case carries the model's JSON, its exact JCS
text and the expected digest. ``test_ocr_digests`` regenerates the file and
byte-compares; run ``python tests/ocr_digests_gen.py`` to rewrite it.
"""

import json
from pathlib import Path

from ai_sdk_m8.schemas import (
    OCR_RESULT_MAX_DEPTH,
    OcrOptions,
    OcrResult,
    ocr_options_hash,
    ocr_result_sha256,
)
from ai_sdk_m8.signed import canonicalize

OUT = Path(__file__).resolve().parents[1] / "ai_sdk_m8" / "testing" / "ocr_digests.json"

OPTIONS: dict[str, OcrOptions] = {
    "no_pages": OcrOptions(),
    "pages_0_2": OcrOptions(pages=(0, 2)),
    "page_0": OcrOptions(pages=(0,)),
}

RESULTS: dict[str, OcrResult] = {
    "one_page_minimal": OcrResult.model_validate(
        {"pages": [{"index": 0, "width_px": 1, "height_px": 1, "markdown": ""}]}
    ),
    "two_pages_full": OcrResult.model_validate(
        {
            "pages": [
                {
                    "index": 0,
                    "width_px": 1240,
                    "height_px": 1754,
                    "dpi": 150,
                    "markdown": ('# Título "1"\n\nTabla\tA\\B — café ☕ 😀 \u0001 end'),
                    "images": [
                        {
                            "image_id": "img-0",
                            "bbox": {"x0": 10, "y0": 20, "x1": 610, "y1": 420},
                        },
                        {
                            "image_id": "img-1",
                            "bbox": {"x0": 0, "y0": 0, "x1": 1240, "y1": 1754},
                        },
                    ],
                    "confidence_bp": 9734,
                },
                {
                    "index": 2,
                    "width_px": 1240,
                    "height_px": 1754,
                    "markdown": "Página 3",
                    "confidence_bp": 0,
                },
            ]
        }
    ),
}


def _options_case(name: str, options: OcrOptions) -> dict[str, object]:
    body = options.model_dump(mode="json")
    return {
        "name": name,
        "options": body,
        "jcs": canonicalize(body).decode("utf-8"),
        "sha256": ocr_options_hash(options),
    }


def _result_case(name: str, result: OcrResult) -> dict[str, object]:
    body = result.model_dump(mode="json")
    return {
        "name": name,
        "result": body,
        "jcs": canonicalize(body, max_depth=OCR_RESULT_MAX_DEPTH).decode("utf-8"),
        "sha256": ocr_result_sha256(result),
    }


def build() -> str:
    """The file's exact text."""
    document = {
        "format": 1,
        "description": (
            "C-01 known-answer vectors: ocr_options_hash = SHA-256(JCS(OcrOptions)) "
            "and ocr_result_sha256 = SHA-256(JCS(OcrResult)), lower-case hex; "
            "jcs is the exact UTF-8 text hashed."
        ),
        "ocr_options_hash": [_options_case(n, o) for n, o in OPTIONS.items()],
        "ocr_result_sha256": [_result_case(n, r) for n, r in RESULTS.items()],
    }
    return json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


if __name__ == "__main__":
    OUT.write_text(build(), encoding="utf-8", newline="\n")
