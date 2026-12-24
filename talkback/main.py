"""Wiring and the loop only. The background process."""

import queue
import time
import traceback
from multiprocessing.connection import Listener
from pathlib import Path

from talkback.client import PIPE
from talkback.log import SETTINGS, chosen_log_dir, write_line

ROOT = Path(__file__).resolve().parent.parent
TRAY_SECONDS = 1.0  # open the icon by then, if nothing was spoken


def main() -> None:
    try:
        listener = Listener(PIPE, "AF_PIPE")
    except PermissionError:
        return  # another copy has the pipe
    # The pipe is claimed before the slow imports, so that a caller can connect.
    from pynput import keyboard

    from talkback.choice import CHOICE, read_words
    from talkback.core import (
        Action,
        Exit,
        State,
        read_choice,
        update,
    )
    from talkback.edges import (
        Edges,
        Player,
        Tray,
        close_icon,
        log_action,
        run_effect,
        start_edges,
    )
    from talkback.settings import key_label, load_settings
    from talkback.tts import load_voice

    settings = load_settings(SETTINGS)
    log_dir = chosen_log_dir(SETTINGS)
    voice = load_voice(ROOT / "models" / "tiny-voca")
    actions: queue.Queue[Action] = queue.Queue()
    player = Player(actions, voice.sample_rate)
    stop_key = keyboard.Key[settings.stop_key]
    hint = f"talkback - press {key_label(settings.stop_key)} to stop speech"
    edges = Edges(actions, queue.Queue(), player, log_dir, CHOICE, Tray(hint))
    chosen, pace = read_choice(read_words(CHOICE), settings.voice, settings.speed)
    now = time.perf_counter()
    due = now + TRAY_SECONDS
    state = State(0, (), False, 0, None, now, chosen, pace, chosen, pace, due, False)
    ready = {"voice": chosen, "speed": pace}
    write_line(log_dir, "Ready", ready)
    start_edges(edges, listener, voice, stop_key)
    try:
        running = True
        while running:
            action = actions.get()
            log_action(log_dir, action)
            state, effects = update(state, action)
            for effect in effects:
                run_effect(effect, edges)
            running = Exit() not in effects
    finally:
        close_icon(edges.tray)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        failure = {"traceback": traceback.format_exc()}
        write_line(chosen_log_dir(SETTINGS), "Crashed", failure)
        raise
