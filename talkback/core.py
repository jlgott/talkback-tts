"""Pure state machine: update(state, action) -> (new_state, effects). No IO here."""

import math
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np
import numpy.typing as npt

from talkback.text import shorter

IDLE_EXIT_SECONDS: float = 2 * 60 * 60
AHEAD: int = 2  # sentences in the player at once: the one playing and the next
SLOWEST: float = 0.5
FASTEST: float = 2.0

Samples = npt.NDArray[np.float32]
Gender = Literal["male", "female"]


# State. Times are seconds on one monotonic clock, taken by the edges.


@dataclass(frozen=True, slots=True)
class State:
    generation: int  # one per message or stop; results of an older one are dropped
    waiting: tuple[str, ...]  # sentences not yet sent to be synthesized
    synthesizing: bool
    queued: int  # sentences in the player that have not ended
    received_at: float | None  # set until the message's first audio
    active_at: float
    voice: Gender  # of the message being spoken
    speed: float
    saved_voice: Gender  # for every text that names none
    saved_speed: float


# Actions: things that happened


@dataclass(frozen=True, slots=True, eq=False)
class Message:
    parts: tuple[str, ...]
    chars: int
    voice: Gender | None  # None: the saved one
    speed: float | None
    at: float


@dataclass(frozen=True, slots=True, eq=False)
class StopAsked:
    at: float


@dataclass(frozen=True, slots=True, eq=False)
class ReadAsked:
    at: float  # the icon was clicked


@dataclass(frozen=True, slots=True, eq=False)
class NothingCopied:
    pass


@dataclass(frozen=True, slots=True, eq=False)
class ChoiceMade:
    voice: Gender | None  # None: not chosen now
    speed: float | None


@dataclass(frozen=True, slots=True, eq=False)
class QuitAsked:
    pass


@dataclass(frozen=True, slots=True, eq=False)
class Tick:
    now: float


@dataclass(frozen=True, slots=True, eq=False)
class Synthesized:
    generation: int
    samples: Samples
    synth_ms: int


@dataclass(frozen=True, slots=True, eq=False)
class TooLong:
    generation: int
    piece: str


@dataclass(frozen=True, slots=True, eq=False)
class Unreadable:
    generation: int


@dataclass(frozen=True, slots=True, eq=False)
class SentenceStarted:
    generation: int
    at: float
    gap_ms: int | None  # silence since the sentence before it; None for the first


@dataclass(frozen=True, slots=True, eq=False)
class SentenceEnded:
    generation: int
    at: float


@dataclass(frozen=True, slots=True, eq=False)
class Silenced:
    ms: int  # from the request to stop until the stream was aborted


@dataclass(frozen=True, slots=True, eq=False)
class Failed:
    generation: int | None
    message: str


Action = (
    Message
    | StopAsked
    | ReadAsked
    | NothingCopied
    | ChoiceMade
    | QuitAsked
    | Tick
    | Synthesized
    | TooLong
    | Unreadable
    | SentenceStarted
    | SentenceEnded
    | Silenced
    | Failed
)


# Effects: things to do


@dataclass(frozen=True, slots=True)
class Synthesize:
    generation: int
    text: str
    voice: Gender
    speed: float


@dataclass(frozen=True, slots=True, eq=False)
class Play:
    generation: int
    samples: Samples


@dataclass(frozen=True, slots=True)
class Silence:
    asked_at: float | None  # cut the sound at once


@dataclass(frozen=True, slots=True)
class CloseStream:
    pass  # let the last samples play out


@dataclass(frozen=True, slots=True)
class FirstAudio:
    ms: int


@dataclass(frozen=True, slots=True)
class ReadClipboard:
    asked_at: float


@dataclass(frozen=True, slots=True)
class Notify:
    message: str


@dataclass(frozen=True, slots=True)
class SaveChoice:
    voice: Gender | None
    speed: float | None


@dataclass(frozen=True, slots=True)
class Exit:
    pass


Effect = (
    Synthesize
    | Play
    | Silence
    | CloseStream
    | FirstAudio
    | ReadClipboard
    | Notify
    | SaveChoice
    | Exit
)


def speaking(state: State) -> bool:
    return state.synthesizing or state.queued > 0 or len(state.waiting) > 0


def to_gender(word: str) -> Gender | None:
    match word:
        case "male" | "female":
            return word
        case _:
            return None


def to_speed(word: str) -> float | None:
    try:
        speed = float(word)
    except ValueError:
        return None
    return speed if math.isfinite(speed) else None


def named_choice(words: str) -> tuple[Gender | None, float | None]:
    """The voice and speed the words name, in any order; None where they do not."""
    voice: Gender | None = None
    speed: float | None = None
    for word in words.lower().split():
        voice = to_gender(word) or voice
        number = to_speed(word)
        speed = speed if number is None else min(max(number, SLOWEST), FASTEST)
    return voice, speed


def read_choice(words: str, voice: Gender, speed: float) -> tuple[Gender, float]:
    """As named_choice, but what the words leave out stays as given."""
    named_voice, named_speed = named_choice(words)
    speed = speed if named_speed is None else named_speed
    return named_voice or voice, min(max(speed, SLOWEST), FASTEST)


def advance(state: State) -> tuple[State, list[Effect]]:
    """Synthesize the next sentence if there is room, or close a finished stream."""
    if not speaking(state):
        return state, [CloseStream()]
    if state.synthesizing or not state.waiting or state.queued >= AHEAD:
        return state, []
    text = state.waiting[0]
    effect = Synthesize(state.generation, text, state.voice, state.speed)
    return replace(state, waiting=state.waiting[1:], synthesizing=True), [effect]


def drop(state: State) -> State:
    """Forget everything being spoken."""
    return replace(
        state,
        generation=state.generation + 1,
        waiting=(),
        synthesizing=False,
        queued=0,
        received_at=None,
    )


def update(state: State, action: Action) -> tuple[State, list[Effect]]:
    match action:
        case Message(parts=parts, voice=voice, speed=speed, at=at):
            fresh = replace(
                drop(state),
                waiting=parts,
                voice=voice or state.saved_voice,
                speed=state.saved_speed if speed is None else speed,
            )
            fresh = replace(fresh, received_at=at, active_at=at)
            fresh, effects = advance(fresh)
            return fresh, [Silence(None), *effects]
        case StopAsked(at=at) | ReadAsked(at=at) if speaking(state):
            return replace(drop(state), active_at=at), [Silence(at)]
        case ReadAsked(at=at):
            return replace(state, active_at=at), [ReadClipboard(at)]
        case NothingCopied():
            return state, [Notify("Copy some text first.")]
        case ChoiceMade(voice=voice, speed=speed):
            # also the text being spoken: the choice wins over its own voice
            chosen = replace(
                state,
                voice=voice or state.voice,
                speed=state.speed if speed is None else speed,
                saved_voice=voice or state.saved_voice,
                saved_speed=state.saved_speed if speed is None else speed,
            )
            return chosen, [SaveChoice(voice, speed)]
        case QuitAsked():
            return drop(state), [Silence(None), Exit()]
        case Tick(now=now) if not speaking(state):
            idle = now - state.active_at > IDLE_EXIT_SECONDS
            return state, [Exit()] if idle else []
        case Synthesized(generation=generation, samples=samples) if (
            generation == state.generation
        ):
            done = replace(state, synthesizing=False, queued=state.queued + 1)
            done, effects = advance(done)
            return done, [Play(generation, samples), *effects]
        case TooLong(generation=generation, piece=piece) if (
            generation == state.generation
        ):
            waiting = (*shorter(piece), *state.waiting)  # one word too long: dropped
            return advance(replace(state, waiting=waiting, synthesizing=False))
        case Unreadable(generation=generation) if generation == state.generation:
            return advance(replace(state, synthesizing=False))
        case SentenceStarted(generation=generation, at=at) if (
            generation == state.generation and state.received_at is not None
        ):
            ms = round((at - state.received_at) * 1000)
            return replace(state, received_at=None), [FirstAudio(ms)]
        case SentenceEnded(generation=generation, at=at) if (
            generation == state.generation
        ):
            return advance(replace(state, queued=state.queued - 1, active_at=at))
        case Failed(generation=generation) if generation == state.generation:
            return drop(state), [Silence(None)]
        case _:
            return state, []
