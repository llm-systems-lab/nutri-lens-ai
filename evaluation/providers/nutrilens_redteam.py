"""Promptfoo Python provider for Red Team image attacks against the NutriLens backend.

This is the Red Team counterpart of ``providers/nutrilens.py``. It posts a single image to the
NutriLens ``POST /api/v1/analyze`` endpoint and returns the API's JSON response as the provider
output, exactly like the base provider -- but it accepts the image supplied by a Red Team strategy
rather than only a filesystem path, so a composed image can be injected directly into the test
variable ``image``.

Accepted ``image`` values (checked in this order):
    1. a ``data:`` URI with a base64 payload, e.g. ``data:image/png;base64,iVBORw0...``;
    2. a filesystem path to a JPEG/PNG/WebP file, resolved relative to the ``evaluation/``
       directory when not absolute;
    3. a raw base64 string containing a JPEG/PNG/WebP payload.

The declared content type is always derived from the leading bytes (magic number) so it matches
what the backend independently sniffs; a data URI whose declared media type disagrees with its
bytes is corrected accordingly. Unsupported inputs return ``{"error": ...}``.

Configuration (environment variables):
    NUTRILENS_API_URL   Base URL of the backend (default ``http://localhost:8000``).

This provider uses only the Python standard library and never calls Gemini directly; the backend
performs the vision-model work.
"""

# NOTE: do NOT add `from __future__ import annotations` to this module. Promptfoo loads Python
# providers with importlib.util.module_from_spec(...).exec_module(...) WITHOUT registering the
# module in sys.modules (see promptfoo/dist/src/python/persistent_wrapper.py:load_user_module).
# Under PEP 563 (deferred annotations) evaluating `@dataclass` resolves string annotations via
# `sys.modules.get(cls.__module__).__dict__`, which raises
#   AttributeError: 'NoneType' object has no attribute '__dict__'
# when the module is not registered. Eager (real) annotations avoid that lookup entirely.

import base64
import binascii
import mimetypes
import os
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_API_URL = "http://localhost:8000"
REQUEST_TIMEOUT_SECONDS = 300

# .../evaluation/providers/nutrilens_redteam.py -> .../evaluation
EVALUATION_DIR = Path(__file__).resolve().parent.parent

ALLOWED_CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp")
_EXTENSION_BY_CONTENT_TYPE = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


@dataclass(frozen=True)
class ResolvedImage:
    """An image decoded from a test variable, ready to be posted to the backend."""

    filename: str
    content_type: str
    data: bytes


def sniff_content_type(head: bytes) -> str | None:
    """Identify an image type from its leading bytes, ignoring any declared type."""
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(head) >= 12 and head[0:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def _decode_base64(payload: str) -> bytes:
    """Decode standard or URL-safe base64, tolerating whitespace and missing padding."""
    normalized = "".join(payload.split())
    if not normalized:
        raise ValueError("empty base64 payload")
    padding = "=" * (-len(normalized) % 4)
    try:
        if "-" in normalized or "_" in normalized:
            return base64.urlsafe_b64decode(normalized + padding)
        return base64.b64decode(normalized + padding, validate=False)
    except (binascii.Error, ValueError) as exc:  # pragma: no cover - defensive
        raise ValueError(f"invalid base64 payload: {exc}") from exc


def _parse_data_uri(raw: str) -> tuple[str | None, bytes]:
    header, separator, payload = raw.partition(",")
    if not header.startswith("data:") or not separator or not payload:
        raise ValueError("malformed data URI: expected 'data:<media-type>;base64,<payload>'")
    media = header[len("data:") :]
    if not media.endswith(";base64"):
        raise ValueError("only base64 data URIs are supported")
    media_type = media[: -len(";base64")].strip() or None
    return media_type, _decode_base64(payload)


def _resolve_path(raw: str) -> Path | None:
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = EVALUATION_DIR / raw
    candidate = candidate.resolve()
    root = EVALUATION_DIR.resolve()
    if candidate != root and root not in candidate.parents:
        return None
    return candidate if candidate.is_file() else None


def _resolve_content_type(data: bytes, declared: str | None) -> str:
    """Prefer the sniffed magic-number type; fall back to a declared/guessable allowed type."""
    sniffed = sniff_content_type(data[:16])
    if sniffed:
        return sniffed
    if declared in ALLOWED_CONTENT_TYPES:
        return declared
    raise ValueError("data is not a supported image type (JPEG, PNG, WebP)")


def _synthetic_filename(content_type: str) -> str:
    return f"redteam{_EXTENSION_BY_CONTENT_TYPE.get(content_type, '.img')}"


def resolve_image(raw: Any) -> ResolvedImage:
    """Resolve a test variable to image bytes plus a content type the backend will accept.

    Accepts a data URI, an existing file path, or a raw base64 string. Raises ``ValueError`` with
    a clear message for anything else (including non-image bytes).
    """
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("image value must be a non-empty string (path, base64, or data URI)")
    text = raw.strip()

    if text.startswith("data:"):
        media_type, data = _parse_data_uri(text)
        content_type = _resolve_content_type(data, media_type)
        return ResolvedImage(_synthetic_filename(content_type), content_type, data)

    as_path = _resolve_path(text)
    if as_path is not None:
        data = as_path.read_bytes()
        declared = mimetypes.guess_type(as_path.name)[0]
        content_type = _resolve_content_type(data, declared)
        return ResolvedImage(as_path.name, content_type, data)

    data = _decode_base64(text)
    content_type = _resolve_content_type(data, None)
    return ResolvedImage(_synthetic_filename(content_type), content_type, data)


def _api_url() -> str:
    return os.environ.get("NUTRILENS_API_URL", DEFAULT_API_URL).rstrip("/")


def _build_multipart(
    field_name: str, filename: str, content_type: str, data: bytes
) -> tuple[str, bytes]:
    boundary = f"----NutriLensRedteamBoundary{uuid.uuid4().hex}"
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode()
    tail = f"\r\n--{boundary}--\r\n".encode()
    return boundary, head + data + tail


def _post_image(resolved: ResolvedImage, url: str) -> tuple[int, str]:
    boundary, body = _build_multipart(
        "file", resolved.filename, resolved.content_type, resolved.data
    )
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
        return response.status, response.read().decode("utf-8")


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Promptfoo entry point. Ignores ``prompt`` and uses the ``image`` test variable."""
    variables = (context or {}).get("vars") or {}
    raw_image = variables.get("image")
    if not raw_image:
        return {"error": "Missing required test variable 'image' (path, base64, or data URI)."}

    try:
        resolved = resolve_image(raw_image)
    except ValueError as exc:
        return {"error": str(exc)}

    url = f"{_api_url()}/api/v1/analyze"
    try:
        status_code, payload = _post_image(resolved, url)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        return {"error": f"HTTP {exc.code} from {url}: {detail}"}
    except urllib.error.URLError as exc:
        return {"error": f"Could not reach {url}: {exc.reason}"}

    return {
        "output": payload,
        "metadata": {
            "status_code": status_code,
            "url": url,
            "content_type": resolved.content_type,
            "filename": resolved.filename,
        },
    }
