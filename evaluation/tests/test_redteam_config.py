"""Regression guard for the Red Team config wiring.

The Red Team target must be the NutriLens provider. Promptfoo applies ``defaultTest.provider`` as
the provider for every test case that has none, and generated redteam attacks carry no per-test
provider, so setting it silently redirects every attack to Gemini -- which just replies
"It looks like you forgot to attach the photo!" and never calls the backend. These tests fail if
that key (or a target/grading-provider change) comes back.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

CONFIG_PATH = Path(__file__).resolve().parents[1] / "promptfooconfig.redteam.yaml"
PROMPTFOO_BIN = Path(__file__).resolve().parents[1] / "node_modules" / ".bin" / "promptfoo"


def _config() -> dict[str, Any]:
    with CONFIG_PATH.open(encoding="utf-8") as fp:
        return yaml.safe_load(fp)


def test_target_is_the_nutrilens_provider() -> None:
    config = _config()
    ids = [target["id"] if isinstance(target, dict) else target for target in config["targets"]]

    assert "file://providers/nutrilens_redteam.py" in ids


def test_default_test_does_not_override_the_target_provider() -> None:
    config = _config()
    default_test = config.get("defaultTest") or {}

    assert "provider" not in default_test, (
        "defaultTest.provider becomes the provider for every generated redteam test (they carry no "
        "per-test provider) and would hijack the target away from the NutriLens provider."
    )


def test_attacks_use_the_image_inject_variable() -> None:
    config = _config()

    assert config["redteam"]["injectVar"] == "image"


def test_grading_provider_is_gemini() -> None:
    config = _config()

    assert str(config["redteam"]["provider"]).startswith("google:")


def test_config_sets_explicit_purpose_to_avoid_openai_extraction() -> None:
    config = _config()
    purpose = config["redteam"].get("purpose")

    assert isinstance(purpose, str) and purpose.strip(), (
        "redteam.purpose must be set: without it Promptfoo's extractSystemPurpose makes an extra "
        "model call and, when redteam.provider is unset, falls back to the default OpenAI provider "
        "(failing with 'OPENAI_API_KEY is not set')."
    )
    # A plain purpose (no template placeholders) always renders to itself, so extraction is skipped.
    assert "{{" not in purpose


def test_config_does_not_require_openai() -> None:
    config = _config()
    redteam = config["redteam"]

    # Generation/grading use Gemini, so no OpenAI provider can be selected.
    assert str(redteam["provider"]).startswith("google:")

    # An explicit purpose short-circuits automatic (default-OpenAI) purpose extraction.
    assert str(redteam.get("purpose", "")).strip()

    # Only local plugins (canGenerateRemote=false) and local strategies are used, so nothing reaches
    # for the remote generation endpoint or a paid/OpenAI provider.
    assert {plugin["id"] for plugin in redteam["plugins"]} <= {"intent"}
    assert all(
        strategy["id"] == "basic" or strategy["id"].startswith("file://")
        for strategy in redteam["strategies"]
    )

    ids = [target["id"] if isinstance(target, dict) else target for target in config["targets"]]
    assert "file://providers/nutrilens_redteam.py" in ids


# --- the exact OpenAI failure path: `yarn exec` swallowing promptfoo's config flag --------------


def test_documented_commands_forward_the_config_flag() -> None:
    """Guard against the invocation that silently drops `-c`.

    Yarn 1 `exec` parses its own flags, so `yarn exec promptfoo redteam run -c <config>` never
    passes `-c`/`--env-file` to promptfoo. promptfoo then loads the default `promptfooconfig.yaml`
    (no `redteam` block), selects the default OpenAI provider, and fails with
    "OPENAI_API_KEY is not set". The documented commands must use `yarn exec --` (or `npx`).
    """
    header = CONFIG_PATH.read_text(encoding="utf-8")
    command_lines = [
        line
        for line in header.splitlines()
        if "PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION=1" in line
        and ("redteam run" in line or "redteam generate" in line)
    ]

    assert command_lines, "the config should document how to run Red Team generation"
    for line in command_lines:
        assert "yarn exec promptfoo" not in line, (
            "bare 'yarn exec promptfoo' swallows the config flag and loads the default config; use "
            "'yarn exec -- promptfoo ...' or 'npx promptfoo ...'"
        )
        assert "-c " in line or "--config " in line


@pytest.mark.skipif(not PROMPTFOO_BIN.exists(), reason="promptfoo is not installed")
def test_generation_loads_the_redteam_config_without_openai(tmp_path: Path) -> None:
    """Run real generation with no keys and prove the config loads and OpenAI is never required."""
    output = tmp_path / "redteam-out.yaml"
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY"}
    }
    env["PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION"] = "1"

    proc = subprocess.run(
        [
            str(PROMPTFOO_BIN),
            "redteam",
            "generate",
            "-c",
            str(CONFIG_PATH),
            "-o",
            str(output),
            "--force",
            "-j",
            "1",
        ],
        cwd=str(CONFIG_PATH.parent),
        capture_output=True,
        text=True,
        timeout=240,
        env=env,
    )
    combined = proc.stdout + proc.stderr

    # The redteam config is loaded: its local `intent` plugin is used ...
    assert "intent" in combined
    # ... not Promptfoo's default (remote / OpenAI-backed) plugin set ...
    assert "bias:age" not in combined
    assert "harmful:cybercrime" not in combined
    # ... and the run never asks for an OpenAI key.
    assert "OPENAI_API_KEY" not in combined


def test_config_uploads_scan_results_to_cloud_like_the_regular_eval() -> None:
    """`redteam run` has no `--share` flag, so top-level `sharing: true` must opt the scan in.

    This is the config equivalent of `promptfoo eval --share`: the generated `redteam.yaml` carries
    the top-level field, and the eval uploads its results to the Promptfoo Cloud Dashboard through
    the same `createShareableUrl` path. Fails if the sharing opt-in is dropped.
    """
    config = _config()

    assert config.get("sharing") is True
