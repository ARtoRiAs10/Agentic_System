"""Legacy entry-point. Delegates to agentic_system.agents.data_quality; state: incidents.json here."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from agentic_system.agents import warehouse_source  # noqa: E402,F401  (legacy import path)
from agentic_system.agents.data_quality import DataQualityMonitor, main  # noqa: E402,F401

if __name__ == "__main__":
    raise SystemExit(main())
