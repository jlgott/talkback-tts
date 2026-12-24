"""Read settings.toml. Fails at startup with a clear message if anything is wrong."""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from pynput import keyboard

from talkback.core import Gender, to_gender


@dataclass(frozen=True, slots=True)
class Settings:
    voice: Gender  # when the flag file does not say
    speed: float
    stop_key: str


def key_label(key: str) -> str:
    """The key as people say it: ctrl_l is Left Ctrl."""
    match key.split("_"):
        case [*name, "l"]:
            words = ["left", *name]
        case [*name, "r"]:
            words = ["right", *name]
        case words:
            pass
    return " ".join(words).title()


def load_settings(path: Path) -> Settings:
    with path.open("rb") as file:
        data = tomllib.load(file)
    voice = to_gender(str(data["voice"]))
    if voice is None:
        raise ValueError("settings.toml: voice must be male or female")
    speed = float(data["speed"])
    if speed <= 0:
        raise ValueError("settings.toml: speed must be above 0")
    stop_key = str(data["stop_key"])
    if stop_key not in keyboard.Key.__members__:
        raise ValueError(f"settings.toml: stop_key '{stop_key}' is not a pynput Key")
    return Settings(voice, speed, stop_key)
