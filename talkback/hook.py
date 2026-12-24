"""Stop hook entry. Standard library only, so that it starts and exits fast.

python -m talkback.hook           reads the hook JSON from stdin
python -m talkback.hook --stop    stops the current speech
python -m talkback.hook --quit    ends the background process
"""

import json
import os
import sys
import time
import traceback
from multiprocessing.connection import Client
from pathlib import Path

from talkback.log import write_line

PIPE = r"\\.\pipe\talkback"
SPEAK, STOP, QUIT = b"S", b"X", b"Q"
START_SECONDS = 5


def flag_path() -> Path:
    override = os.environ.get("TALKBACK_FLAG")
    return Path(override) if override else Path.home() / ".claude" / "speech-enabled"


def chosen_voice(flag: Path) -> str:
    """The flag file may hold "male" or "female"; anything else is no choice."""
    word = flag.read_text(encoding="utf-8-sig", errors="replace").strip().lower()
    return word if word in ("male", "female") else ""


def send(message: bytes) -> None:
    with Client(PIPE, "AF_PIPE") as connection:
        connection.send_bytes(message)


def start_background() -> None:
    import subprocess

    # pythonw: no console window
    python = Path(sys.executable).with_name("pythonw.exe")
    subprocess.Popen(
        [str(python), "-m", "talkback.main"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        close_fds=True,
    )


def speak() -> None:
    flag = flag_path()
    if not flag.exists():
        return
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    text = data.get("last_assistant_message") or ""
    if not text:
        return
    # one line with the voice, then the text
    body = f"{chosen_voice(flag)}\n{text}"
    message = SPEAK + body.encode("utf-8", errors="replace")
    try:
        send(message)
        return
    except OSError:
        start_background()
    deadline = time.monotonic() + START_SECONDS
    while True:
        time.sleep(0.01)
        try:
            send(message)
            return
        except OSError:
            if time.monotonic() > deadline:
                raise


def control(message: bytes) -> None:
    try:
        send(message)
    except OSError:
        pass  # no background process: nothing to stop


def main() -> None:
    match sys.argv[1:]:
        case ["--stop"]:
            control(STOP)
        case ["--quit"]:
            control(QUIT)
        case _:
            speak()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        write_line("HookFailed", {"traceback": traceback.format_exc()})
        raise
