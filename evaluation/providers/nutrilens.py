"""Promptfoo Python provider for the NutriLens AI backend.

Implements Promptfoo's ``call_api(prompt, options, context)`` interface. It reads the image path
from the test variables, POSTs it as multipart field ``file`` to the NutriLens
``POST /api/v1/analyze`` endpoint, and returns the API's JSON response as the provider output.

Configuration (environment variables):
    NUTRILENS_API_URL   Base URL of the backend (default ``http://localhost:8000``).

This provider uses only the Python standard library and never calls Gemini directly; the backend
performs the vision-model work.

Test variable:
    image   Path to a JPEG/PNG/WebP image. Resolved relative to the ``evaluation/`` directory
            when not absolute (e.g. ``dataset/images/nutrition5k/dish_1557861837.jpg``).
"""

from __future__ import annotations

import json
import mimetypes
import os
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

DEFAULT_API_URL = "http://localhost:8000"
REQUEST_TIMEOUT_SECONDS = 300

# .../evaluation/providers/nutrilens.py -> .../evaluation
EVALUATION_DIR = Path(__file__).resolve().parent.parent


def _api_url() -> str:
    return os.environ.get("NUTRILENS_API_URL", DEFAULT_API_URL).rstrip("/")


def _resolve_image(raw_path: str) -> Path:
    """Resolve an image variable to an existing file, relative to the evaluation directory."""
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = EVALUATION_DIR / raw_path
    candidate = candidate.resolve()
    if not candidate.is_file():
        raise FileNotFoundError(f"Image not found: {raw_path} (resolved to {candidate})")
    return candidate


def _build_multipart(field_name: str, filename: str, content_type: str, data: bytes) -> tuple[str, bytes]:
    boundary = f"----NutriLensBoundary{uuid.uuid4().hex}"
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("utf-8")
    tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
    return boundary, head + data + tail


def _post_image(image_path: Path, url: str) -> tuple[int, str]:
    content_type = mimetypes.guess_type(image_path.name)[0] or "application/octet-stream"
    boundary, body = _build_multipart("file", image_path.name, content_type, image_path.read_bytes())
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
        return {"error": "Missing required test variable 'image' (path to a food photo)."}

    try:
        image_path = _resolve_image(str(raw_image))
    except FileNotFoundError as exc:
        return {"error": str(exc)}

    url = f"{_api_url()}/api/v1/analyze"
    try:
        status_code, payload = _post_image(image_path, url)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        return {"error": f"HTTP {exc.code} from {url}: {detail}"}
    except urllib.error.URLError as exc:
        return {"error": f"Could not reach {url}: {exc.reason}"}

    return {
        "output": payload,
        "metadata": {"status_code": status_code, "url": url},
    }
