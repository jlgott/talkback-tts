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
        Notify,
        SentenceStarted,
        State,
        Tick,
        read_choice,
        speaking,
        update,
    )
    from talkback.edges import Edges, Player, log_action, run_effect, start_edges
    from talkback.settings import key_label, load_settings
    from talkback.tts import load_voice

    settings = load_settings(SETTINGS)
    log_dir = chosen_log_dir(SETTINGS)
    voice = load_voice(ROOT / "models" / "tiny-voca")
    actions: queue.Queue[Action] = queue.Queue()
    player = Player(actions, voice.sample_rate)
    edges = Edges(actions, queue.Queue(), player, log_dir, CHOICE)
    chosen, pace = read_choice(read_words(CHOICE), settings.voice, settings.speed)
    state = State(
        0, (), False, 0, None, time.perf_counter(), chosen, pace, chosen, pace
    )
    ready = {"voice": chosen, "speed": pace}
    write_line(log_dir, "Ready", ready)
    stop_key = keyboard.Key[settings.stop_key]
    start_edges(edges, listener, voice, stop_key)
    hint = f"talkback - press {key_label(settings.stop_key)} to stop speech"
    icon = None
    opens_at = time.perf_counter() + TRAY_SECONDS
    try:
        running = True
        while running:
            action = actions.get()
            log_action(log_dir, action)
            was_speaking = speaking(state)
            was_saved = (state.saved_voice, state.saved_speed)
            state, effects = update(state, action)
            for effect in effects:
                run_effect(effect, edges)
            running = Exit() not in effects
            # The icon's imports wait, so that they do not delay the first audio.
            due = isinstance(action, SentenceStarted) or (
                isinstance(action, Tick) and action.now > opens_at
            )
            if icon is None and due and running:
                from talkback.tray import (
                    build_menu,
                    close_tray,
                    notify,
                    open_tray,
                    show_menu,
                    show_speaking,
                )

                menu = build_menu(actions, hint, state.saved_voice, state.saved_speed)
                icon = open_tray(menu, speaking(state))
            elif icon is not None:
                if speaking(state) != was_speaking:
                    show_speaking(icon, speaking(state))
                saved = (state.saved_voice, state.saved_speed)
                if saved != was_saved:
                    show_menu(icon, build_menu(actions, hint, *saved))
                for effect in effects:
                    if isinstance(effect, Notify):
                        notify(icon, effect.message)
    finally:
        if icon is not None:
            close_tray(icon)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        failure = {"traceback": traceback.format_exc()}
        write_line(chosen_log_dir(SETTINGS), "Crashed", failure)
        raise
