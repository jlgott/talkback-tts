"""tiny-voca ONNX: synthesize(voice, sentence) -> samples."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import onnxruntime as ort
from dizione.engine import Phonemizer
from dizione.symbols import tokenize

from talkback.core import Gender, Samples

PEAK = 0.99
THREADS = 4

Refusal = Literal["too_long", "unreadable"]


@dataclass(frozen=True, slots=True)
class Voice:
    session: ort.InferenceSession
    phonemizer: Phonemizer
    male: int  # index of the speaker M2
    female: int  # index of the speaker F2
    speed: float
    max_phones: int
    max_frames: int
    sample_rate: int


def load_voice(model_dir: Path, speed: float) -> Voice:
    meta = json.loads((model_dir / "tiny-voca.json").read_text(encoding="utf-8"))
    options = ort.SessionOptions()
    options.intra_op_num_threads = THREADS
    session = ort.InferenceSession(
        str(model_dir / "tiny-voca.onnx"), options, providers=["CPUExecutionProvider"]
    )
    return Voice(
        session=session,
        phonemizer=Phonemizer(model_dir / "phonemizer"),
        male=meta["voices"].index("M2"),
        female=meta["voices"].index("F2"),
        speed=speed,
        max_phones=meta["max_tokens"] - 12,
        max_frames=meta["max_frames"],
        sample_rate=meta["sample_rate"],
    )


def synthesize(voice: Voice, text: str, gender: Gender) -> Samples | Refusal:
    try:
        phones = tokenize(voice.phonemizer.pieces(text))
    except ValueError:  # nothing to pronounce
        return "unreadable"
    if len(phones) > voice.max_phones:
        return "too_long"
    speaker = voice.male if gender == "male" else voice.female
    feeds = {
        "tokens": np.array([phones.ids], dtype=np.int64),
        "stress": np.array([phones.stress], dtype=np.int64),
        "voice": np.array([speaker], dtype=np.int64),
        "speed": np.array([voice.speed], dtype=np.float32),
        "pitch_shift": np.array([0.0], dtype=np.float32),
        "pitch_range": np.array([1.0], dtype=np.float32),
    }
    audio, durations = voice.session.run(None, feeds)
    if np.asarray(durations).sum() > voice.max_frames:
        return "too_long"
    samples = np.asarray(audio, dtype=np.float32)[0]
    if not np.isfinite(samples).all():
        raise RuntimeError("model produced non-finite audio")
    loudest = float(np.abs(samples).max())
    return samples * (PEAK / loudest) if loudest > PEAK else samples
