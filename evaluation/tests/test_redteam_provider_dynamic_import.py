"""Regression test for Promptfoo's dynamic Python provider loading mechanism.

Promptfoo's Python worker (`promptfoo/dist/src/python/persistent_wrapper.py:load_user_module`)
imports a provider with::

    spec = importlib.util.spec_from_file_location(module_name, script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

It never inserts the module into ``sys.modules``. With ``from __future__ import annotations``
(PEP 563) and a ``@dataclass``, ``dataclasses`` resolves the string field annotations through
``sys.modules.get(cls.__module__).__dict__``; the missing registration makes that ``None`` and
raises ``AttributeError: 'NoneType' object has no attribute '__dict__'`` at import time.

This test reproduces that exact load path and fails if the provider regresses.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

PROVIDER_PATH = Path(__file__).resolve().parents[1] / "providers" / "nutrilens_redteam.py"


def test_provider_loads_through_promptfoo_dynamic_import() -> None:
    module_name = PROVIDER_PATH.stem
    script_dir = str(PROVIDER_PATH.parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)

    # Faithfully reproduce load_user_module: no sys.modules registration before exec_module.
    saved = sys.modules.pop(module_name, None)
    try:
        spec = importlib.util.spec_from_file_location(module_name, str(PROVIDER_PATH))
        assert spec is not None and spec.loader is not None

        module = importlib.util.module_from_spec(spec)
        # The loader deliberately does not register the module; that is what breaks dataclasses.
        assert module_name not in sys.modules

        spec.loader.exec_module(module)  # must not raise
    finally:
        if saved is not None:
            sys.modules[module_name] = saved

    assert callable(module.call_api)
    # The `@dataclass(frozen=True)` must have been built successfully.
    instance = module.ResolvedImage("redteam.png", "image/png", b"\x89PNG")
    assert instance.filename == "redteam.png"
    assert instance.data == b"\x89PNG"
