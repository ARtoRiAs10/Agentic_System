"""Legacy entry-point (unchanged CLI). Delegates to agentic_system.agents.project_manager,
with state kept in this folder (memory.json) as before."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentic_system.agents.project_manager import ProjectManager, main  # noqa: E402,F401

if __name__ == "__main__":
    raise SystemExit(main())
