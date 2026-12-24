"""All IO: pipe, clock, stop key, clipboard, synthesis thread, audio out, log."""

import ctypes
import queue
import threading
import time
import traceback
from collections import deque
from ctypes import wintypes
from dataclasses import dataclass, field, fields
from functools import partial
from multiprocessing.connection import Listener
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import numpy as np
import numpy.typing as npt
import sounddevice as sd
from pynput import keyboard

from talkback.choice import write_choice
from talkback.client import QUIT, SAVE, SPEAK, STOP
from talkback.core import (
    Action,
    ChoiceMade,
    CloseStream,
    Effect,
    Exit,
    Failed,
    FirstAudio,
    Message,
    NothingCopied,
    Notify,
    OpenIcon,
    Play,
    QuitAsked,
    ReadClipboard,
    Samples,
    SaveChoice,
    SentenceEnded,
    SentenceStarted,
    ShowMenu,
    ShowSpeaking,
    Silence,
    Silenced,
    StopAsked,
    Synthesize,
    Synthesized,
    Tick,
    TooLong,
    Unreadable,
    named_choice,
)
from talkback.log import write_line
from talkback.text import spoken
from talkback.tts import Voice, synthesize

if TYPE_CHECKING:
    import pystray  # at run time only when the icon opens

TICK_SECONDS = 1.0
CF_UNICODETEXT = 13
OPEN_TRIES = 10


@dataclass(frozen=True, slots=True, eq=False)
class Clip:
    generation: int
    samples: Samples


@dataclass(slots=True)
class Player:
    actions: queue.Queue[Action]
    sample_rate: int
    clips: deque[Clip] = field(default_factory=deque)
    position: int = 0  # samples of the first clip already played
    gap: int | None = None  # silent samples since the last clip ended
    stream: sd.OutputStream | None = None


@dataclass(slots=True)
class Tray:
    hint: str
    icon: "pystray.Icon | None" = None  # set while it is open


@dataclass(frozen=True, slots=True)
class Edges:
    actions: queue.Queue[Action]
    requests: queue.Queue[Synthesize]
    player: Player
    log_dir: Path | None  # None: the log stays in memory
    choice_path: Path
    tray: Tray


# Pipe, clock, key


def to_action(message: bytes, at: float) -> Action | None:
    kind, body = message[:1], message[1:]
    if kind == SPEAK:
        words, _, text = body.decode("utf-8").partition("\n")
        voice, speed = named_choice(words)
        return Message(spoken(text), len(text), voice, speed, at)
    if kind == SAVE:
        return ChoiceMade(*named_choice(body.decode("utf-8")))
    if kind == STOP:
        return StopAsked(at)
    if kind == QUIT:
        return QuitAsked()
    return None


def receive(actions: queue.Queue[Action], listener: Listener) -> None:
    while True:
        try:
            with listener.accept() as connection:
                action = to_action(connection.recv_bytes(), time.perf_counter())
            if action is not None:
                actions.put(action)
        except Exception:  # noqa: BLE001 - a worker thread must report, never die
            actions.put(Failed(None, traceback.format_exc()))
            time.sleep(0.1)


def tick(actions: queue.Queue[Action]) -> None:
    while True:
        actions.put(Tick(time.perf_counter()))
        time.sleep(TICK_SECONDS)


@dataclass(slots=True)
class Held:
    down: bool = False


def on_press(
    actions: queue.Queue[Action],
    stop_key: keyboard.Key,
    held: Held,
    key: keyboard.Key | keyboard.KeyCode | None,
) -> None:
    """Windows repeats key-down while held: ask to stop only the first time."""
    if key == stop_key and not held.down:
        held.down = True
        actions.put(StopAsked(time.perf_counter()))


def on_release(
    stop_key: keyboard.Key,
    held: Held,
    key: keyboard.Key | keyboard.KeyCode | None,
) -> None:
    if key == stop_key:
        held.down = False


LLKHF_INJECTED = 0x10


class KeyData(Protocol):
    flags: int


def ignore_injected(msg: int, data: KeyData) -> bool:
    """pynput win32 filter: False hides injected keys from the callbacks."""
    return not data.flags & LLKHF_INJECTED


def start_edges(
    edges: Edges,
    listener: Listener,
    voice: Voice,
    stop_key: keyboard.Key,
) -> None:
    held = Held()
    keyboard.Listener(
        on_press=partial(on_press, edges.actions, stop_key, held),
        on_release=partial(on_release, stop_key, held),
        win32_event_filter=ignore_injected,
    ).start()
    threading.Thread(
        target=receive, args=(edges.actions, listener), daemon=True
    ).start()
    threading.Thread(target=tick, args=(edges.actions,), daemon=True).start()
    threading.Thread(
        target=synthesis, args=(edges.actions, edges.requests, voice), daemon=True
    ).start()


# Synthesis thread


def synthesis(
    actions: queue.Queue[Action], requests: queue.Queue[Synthesize], voice: Voice
) -> None:
    while True:
        request = requests.get()
        try:
            started = time.perf_counter()
            result = synthesize(voice, request.text, request.voice, request.speed)
            ms = round((time.perf_counter() - started) * 1000)
            # an array cannot be matched against a string: tell them apart first
            if not isinstance(result, str):
                actions.put(Synthesized(request.generation, result, ms))
            elif result == "too_long":
                actions.put(TooLong(request.generation, request.text))
            else:
                actions.put(Unreadable(request.generation))
        except Exception:  # noqa: BLE001 - a worker thread must report, never die
            actions.put(Failed(request.generation, traceback.format_exc()))


# Clipboard: read only when asked, never changed


def read_clipboard_text() -> str:
    """The copied text; "" when the clipboard holds none."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.OpenClipboard.argtypes = (wintypes.HWND,)
    user32.GetClipboardData.argtypes = (wintypes.UINT,)
    user32.GetClipboardData.restype = ctypes.c_void_p
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GlobalLock.argtypes = (ctypes.c_void_p,)
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = (ctypes.c_void_p,)
    for _ in range(OPEN_TRIES):  # another program may hold it for a moment
        if user32.OpenClipboard(None):
            break
        time.sleep(0.01)
    else:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        pointer = kernel32.GlobalLock(handle) if handle else None
        if not pointer:
            return ""
        try:
            return ctypes.wstring_at(pointer)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def clipboard_action(request: ReadClipboard) -> Action:
    copied = read_clipboard_text()
    text = copied.encode("utf-8", errors="replace").decode("utf-8")
    if not text.strip():
        return NothingCopied()
    parts = spoken(text)
    return Message(parts, len(text), None, None, request.asked_at)


# Audio out


def fill(
    player: Player,
    out: npt.NDArray[np.float32],
    frames: int,
    time_info: object,
    status: sd.CallbackFlags,
) -> None:
    """Each sentence starts on the sample where the one before it ended."""
    filled = 0
    while filled < frames and player.clips:
        clip = player.clips[0]
        if player.position == 0:
            gap = player.gap
            gap_ms = None if gap is None else round(gap * 1000 / player.sample_rate)
            started = SentenceStarted(clip.generation, time.perf_counter(), gap_ms)
            player.actions.put(started)
        count = min(frames - filled, len(clip.samples) - player.position)
        end = player.position + count
        out[filled : filled + count, 0] = clip.samples[player.position : end]
        filled += count
        player.position = end
        if end == len(clip.samples):
            player.clips.popleft()
            player.position = 0
            player.gap = 0
            player.actions.put(SentenceEnded(clip.generation, time.perf_counter()))
    out[filled:] = 0
    if player.gap is not None and not player.clips:
        player.gap += frames - filled


def play(player: Player, clip: Clip, log_dir: Path | None) -> None:
    player.clips.append(clip)
    if player.stream is None:
        player.stream = sd.OutputStream(
            samplerate=player.sample_rate,
            channels=1,
            dtype="float32",
            latency="low",
            callback=partial(fill, player),
        )
        player.stream.start()
        ms = round(player.stream.latency * 1000)
        write_line(log_dir, "StreamOpened", {"latency_ms": ms})


def close(player: Player, abort: bool) -> None:
    """abort cuts the sound at once; otherwise what is buffered plays out."""
    if player.stream is not None:
        if abort:
            player.stream.abort()
        else:
            player.stream.stop()
        player.stream.close()
        player.stream = None
    player.clips.clear()
    player.position = 0
    player.gap = None


# Log and effects


def action_fields(action: Action) -> dict[str, str | int | float | None]:
    """The logged fields of an action. Never the text, only counts."""
    match action:
        case Message(parts=parts, chars=chars, voice=voice, speed=speed):
            counts = {"chars": chars, "sentences": len(parts)}
            return {**counts, "voice": voice, "speed": speed}
        case Synthesized(generation=generation, samples=samples, synth_ms=ms):
            return {"generation": generation, "synth_ms": ms, "samples": len(samples)}
        case TooLong(generation=generation, piece=piece):
            return {"generation": generation, "chars": len(piece)}
        case _:
            return {item.name: getattr(action, item.name) for item in fields(action)}


def log_action(log_dir: Path | None, action: Action) -> None:
    if not isinstance(action, Tick):  # one a second: noise
        write_line(log_dir, type(action).__name__, action_fields(action))


def run_effect(effect: Effect, edges: Edges) -> None:
    match effect:
        case Synthesize():
            edges.requests.put(effect)
        case Play(generation=generation, samples=samples):
            try:
                play(edges.player, Clip(generation, samples), edges.log_dir)
            except sd.PortAudioError:
                edges.actions.put(Failed(generation, traceback.format_exc()))
        case Silence(asked_at=asked_at):
            close(edges.player, abort=True)
            if asked_at is not None:
                ms = round((time.perf_counter() - asked_at) * 1000)
                edges.actions.put(Silenced(ms))
        case CloseStream():
            close(edges.player, abort=False)
        case FirstAudio(ms=ms):
            write_line(edges.log_dir, "FirstAudio", {"ms": ms})
        case SaveChoice(voice=voice, speed=speed):
            words = " ".join(str(word) for word in (voice, speed) if word is not None)
            try:
                write_choice(edges.choice_path, words)
            except OSError:
                edges.actions.put(Failed(None, traceback.format_exc()))
        case ReadClipboard():
            try:
                edges.actions.put(clipboard_action(effect))
            except Exception:  # noqa: BLE001 - a click must never end the process
                edges.actions.put(Failed(None, traceback.format_exc()))
        case OpenIcon(speaking=speaking, voice=voice, speed=speed):
            from talkback import tray  # pystray and Pillow load only here

            menu = tray.build_menu(edges.actions, edges.tray.hint, voice, speed)
            edges.tray.icon = tray.open_tray(menu, speaking)
        case ShowSpeaking(speaking=speaking) if edges.tray.icon is not None:
            from talkback import tray

            tray.show_speaking(edges.tray.icon, speaking)
        case ShowMenu(voice=voice, speed=speed) if edges.tray.icon is not None:
            from talkback import tray

            menu = tray.build_menu(edges.actions, edges.tray.hint, voice, speed)
            tray.show_menu(edges.tray.icon, menu)
        case Notify(message=message) if edges.tray.icon is not None:
            from talkback import tray

            tray.notify(edges.tray.icon, message)
        case Exit():
            write_line(edges.log_dir, "Exit", {})


def close_icon(holder: Tray) -> None:
    if holder.icon is not None:
        from talkback import tray

        tray.close_tray(holder.icon)
