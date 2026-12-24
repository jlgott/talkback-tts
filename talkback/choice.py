"""The saved voice and speed: words such as "male 1.5". Standard library only."""

import math
from pathlib import Path

CHOICE = Path(__file__).resolve().parent.parent / "choice"


def read_words(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return ""  # no choice yet: settings.toml decides


def is_speed(word: str) -> bool:
    try:
        return math.isfinite(float(word))
    except ValueError:
        return False


def write_choice(path: Path, words: str) -> None:
    """Add words to the saved ones; the last voice and the last speed win."""
    voice, speed = "", ""
    for word in f"{read_words(path)} {words}".lower().split():
        if word in ("male", "female"):
            voice = word
        elif is_speed(word):
            speed = word
    path.write_text(f"{voice} {speed}".strip() + "\n", encoding="utf-8")
