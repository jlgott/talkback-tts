"""One JSON line per event, in log/YYYY-MM-DD.jsonl (UTC). Standard library only."""

import json
from datetime import UTC, datetime
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parent.parent / "log"


def write_line(event: str, fields: dict[str, str | int | float | None]) -> None:
    now = datetime.now(UTC)
    line = {"t": now.isoformat(), "event": event, **fields}
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / f"{now.date().isoformat()}.jsonl"
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(line) + "\n")
