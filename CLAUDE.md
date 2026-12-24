# talkback: rules for every agent

Offline spoken replies for Claude Code on Windows. A Stop hook hands the final reply to a
background process, which reads it aloud. Nothing leaves the machine.

## The one architecture rule: state + action -> new state

    update(state, action) -> (new_state, effects)

- `State`, `Action` and `Effect` are frozen typed dataclasses; unions of them, used with `match`.
- `update` is PURE: no IO, no clocks, no globals. Times arrive inside actions.
- All IO lives in edges: pipe, flag file, stop key, synthesis thread, audio out, log.
- `main` only wires: `action = queue.get(); state, effects = update(state, action); run(effects)`.

## Write it to port to Rust

- Everything is typed. `uv run ruff check` and `uv run ty check` must be clean.
- No dicts as state, no inheritance, no nested functions or factories, no `Any`.
- Super simple. Readable beats clever.

## Other rules

- No network calls at runtime. Model files live in `models/`.
- Python only via the `uv` venv in this folder. Ask before adding a dependency.
- `hook.py` and `log.py` use the standard library only: the hook must start fast.
- Never log the reply text.
- `vendor/` is third-party code: do not edit it.
- One change per commit.

## Layout

- `talkback/core.py`: State, Action, Effect and `update`.
- `talkback/text.py`: `spoken(markdown)`, the sentences to say. Pure.
- `talkback/tts.py`: tiny-voca ONNX, `synthesize(voice, sentence, gender, speed)`.
- `talkback/edges.py`: all IO of the background process, effect runner.
- `talkback/hook.py`: Stop hook entry, `--stop`, `--quit`.
- `talkback/settings.py`: load and check `settings.toml`.
- `talkback/log.py`: one JSON line per event; to `log/` only when `log = true`, else in memory.
- `talkback/main.py`: wiring and the loop only.
