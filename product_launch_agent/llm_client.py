"""Legacy shim — implementation now lives in agentic_system.llm.client."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentic_system.llm.client import *  # noqa: F401,F403,E402
