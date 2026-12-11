"""Make the Promptfoo assertion module importable from these tests."""

import sys
from pathlib import Path

ASSERTIONS_DIR = Path(__file__).resolve().parents[1] / "assertions"
if str(ASSERTIONS_DIR) not in sys.path:
    sys.path.insert(0, str(ASSERTIONS_DIR))
