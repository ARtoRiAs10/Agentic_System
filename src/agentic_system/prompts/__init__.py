"""Prompts as versioned files (Module D). Edit the .txt files, not code."""

from pathlib import Path

_DIR = Path(__file__).parent


def load_prompt(name: str) -> str:
    path = _DIR / f"{name}.txt"
    return path.read_text(encoding="utf-8").strip()
