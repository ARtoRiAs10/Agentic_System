"""Legacy entry-point. Delegates to agentic_system.agents.product_launch; state: launch_state.json here.
Usage: python agent.py ["<brief>"]"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentic_system.agents import external_apis  # noqa: E402,F401  (legacy import path)
from agentic_system.agents.product_launch import ProductLaunchAgent, main  # noqa: E402,F401

if __name__ == "__main__":
    raise SystemExit(main())
