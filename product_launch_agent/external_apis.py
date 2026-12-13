"""Legacy shim -> agentic_system.agents.external_apis."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentic_system.agents.external_apis import *  # noqa: F401,F403,E402
