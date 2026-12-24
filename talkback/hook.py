"""Claude Code Stop hook: hook JSON on stdin -> talkback. Standard library only.

python -m talkback.hook [--stop | --quit]

Speaks only while the flag file exists. Its words name the voice and the speed.
"""

import json
import sys
import traceback
from pathlib import Path

from talkback.client import quit_background, send_words, stop
from talkback.log import SETTINGS, chosen_log_dir, write_line

FLAG = Path.home() / ".claude" / "speech-enabled"


def speak() -> None:
    if not FLAG.exists():
        return
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    text = data.get("last_assistant_message") or ""
    if text:
        words = FLAG.read_text(encoding="utf-8-sig", errors="replace").split()
        send_words(" ".join(words), text)


def main() -> None:
    match sys.argv[1:]:
        case ["--stop"]:
            stop()
        case ["--quit"]:
            quit_background()
        case _:
            speak()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        failure = {"traceback": traceback.format_exc()}
        write_line(chosen_log_dir(SETTINGS), "HookFailed", failure)
        raise
