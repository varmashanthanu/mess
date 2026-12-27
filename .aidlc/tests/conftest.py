"""Make CLI modules importable for both whole-suite and individual test runs."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
