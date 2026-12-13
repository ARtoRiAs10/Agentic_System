import os
import runpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
os.environ.setdefault("AGENTIC_TAB", sys.argv[0].split("/")[-2] if len(sys.argv[0].split("/")) > 1 else "")
runpy.run_path(str(root.parent / "app.py"), run_name="__main__")
