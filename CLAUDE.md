# talkback: rules for every agent

An offline speaker for Windows: any program hands text to a background process, which reads it
aloud. Nothing leaves the machine.

## The one architecture rule: state + action -> new state

    update(state, action) -> (new_state, effects)

- `State`, `Action` and `Effect` are frozen typed dataclasses; unions of them, used with `match`.
- `update` is PURE: no IO, no clocks, no globals. Times arrive inside actions.
- All IO lives in edges: pipe, clock, stop key, clipboard, synthesis thread, audio out, log.
- `main` only wires: `action = queue.get(); state, effects = update(state, action); run(effects)`.

## Write it to port to Rust

- Everything is typed. `uv run ruff check` and `uv run ty check` must be clean.
- No dicts as state, no inheritance, no nested functions or factories, no `Any`.
- Super simple. Readable beats clever.

## Other rules

- No network calls at runtime. Model files live in `models/`.
- Python only via the `uv` venv in this folder. Ask before adding a dependency.
- `client.py`, `choice.py` and `log.py` use the standard library only: a caller must start fast.
- Never log the text being spoken.
- `vendor/` is third-party code: do not edit it.
- One change per commit.

## Layout

- `talkback/core.py`: State, Action, Effect and `update`.
- `talkback/text.py`: `spoken(markdown)`, the sentences to say. Pure.
- `talkback/tts.py`: tiny-voca ONNX, `synthesize(voice, sentence, gender, speed)`.
- `talkback/edges.py`: all IO of the background process, effect runner.
- `talkback/tray.py`: the icon by the clock (`pystray`): draw it, show it, post what was clicked.
- `talkback/client.py`: the public API, `say`, `stop`, `save_choice`, `quit_background`.
- `talkback/choice.py`: read and write `choice`, the saved voice and speed (git-ignored).
- `talkback/__main__.py`: the command line.
- `talkback/settings.py`: load and check `settings.toml`.
- `talkback/log.py`: one JSON line per event; to `log/` only when `log = true`, else in memory.
- `talkback/main.py`: wiring and the loop only.
