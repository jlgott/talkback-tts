"""Wiring and the loop only. The background process."""

import queue
import time
import traceback
from multiprocessing.connection import Listener
from pathlib import Path

from talkback.client import PIPE
from talkback.log import SETTINGS, chosen_log_dir, write_line

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    try:
        listener = Listener(PIPE, "AF_PIPE")
    except PermissionError:
        return  # another copy has the pipe
    # The pipe is claimed before the slow imports, so that a caller can connect.
    from pynput import keyboard

    from talkback.core import Action, Exit, State, update
    from talkback.edges import Edges, Player, log_action, run_effect, start_edges
    from talkback.settings import load_settings
    from talkback.tts import load_voice

    settings = load_settings(SETTINGS)
    log_dir = chosen_log_dir(SETTINGS)
    voice = load_voice(ROOT / "models" / "tiny-voca")
    actions: queue.Queue[Action] = queue.Queue()
    player = Player(actions, voice.sample_rate)
    edges = Edges(actions, queue.Queue(), player, log_dir)
    state = State(
        0, (), False, 0, None, time.perf_counter(), settings.voice, settings.speed
    )
    ready = {"voice": settings.voice, "speed": settings.speed}
    write_line(log_dir, "Ready", ready)
    stop_key = keyboard.Key[settings.stop_key]
    start_edges(edges, listener, voice, settings.voice, settings.speed, stop_key)
    running = True
    while running:
        action = actions.get()
        log_action(log_dir, action)
        state, effects = update(state, action)
        for effect in effects:
            run_effect(effect, edges)
        running = Exit() not in effects


if __name__ == "__main__":
    try:
        main()
    except Exception:
        failure = {"traceback": traceback.format_exc()}
        write_line(chosen_log_dir(SETTINGS), "Crashed", failure)
        raise
