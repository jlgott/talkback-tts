"""One JSON line per event. Standard library only.

Written to log/YYYY-MM-DD.jsonl (UTC) when settings.toml says log = true, else only
kept in memory.
"""

import json
from collections import deque
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "log"
SETTINGS = ROOT / "settings.toml"
RECENT: deque[str] = deque(maxlen=200)  # the log when it is not written to disk


def chosen_log_dir(settings: Path) -> Path | None:
    """LOG_DIR if the settings file says log = true; None keeps the log in memory."""
    import tomllib  # here: the hook needs it only when it has a failure to write

    try:
        with settings.open("rb") as file:
            data = tomllib.load(file)
    except (OSError, ValueError):  # must not hide the failure that is being logged
        return None
    return LOG_DIR if data.get("log") is True else None


def write_line(
    log_dir: Path | None, event: str, fields: Mapping[str, str | int | float | None]
) -> None:
    now = datetime.now(UTC)
    line = {"t": now.isoformat(), "event": event, **fields}
    if log_dir is None:
        RECENT.append(json.dumps(line))
        return
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"{now.date().isoformat()}.jsonl"
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(line) + "\n")
