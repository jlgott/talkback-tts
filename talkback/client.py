"""The public API: text in, speech out. Standard library only.

A background process holds the model and speaks; it is started when needed.
"""

import sys
import time
from multiprocessing.connection import Client
from pathlib import Path

from talkback.choice import CHOICE, write_choice

PIPE = r"\\.\pipe\talkback"
SPEAK, STOP, QUIT, SAVE = b"S", b"X", b"Q", b"C"
START_SECONDS = 5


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


def send_words(words: str, text: str) -> None:
    """Say text. words is one line naming a voice, a speed, both or neither."""
    message = SPEAK + f"{words}\n{text}".encode("utf-8", errors="replace")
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


def to_words(voice: str, speed: float | None) -> str:
    return voice if speed is None else f"{voice} {speed}"


def say(text: str, voice: str = "", speed: float | None = None) -> None:
    """voice is "male" or "female". What is left out is the saved choice."""
    if text:
        send_words(to_words(voice, speed), text)


def save_choice(voice: str = "", speed: float | None = None) -> None:
    """Make this the voice and speed of every text that names none."""
    words = to_words(voice, speed)
    try:
        send(SAVE + words.encode("utf-8"))  # the icon's marks follow
    except OSError:
        write_choice(CHOICE, words)  # not running: no need to start it


def send_if_running(message: bytes) -> None:
    try:
        send(message)
    except OSError:
        pass  # no background process: nothing to stop


def stop() -> None:
    send_if_running(STOP)


def quit_background() -> None:
    send_if_running(QUIT)
