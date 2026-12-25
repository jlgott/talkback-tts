# talkback

**Windows only. English only.**

An offline text-to-speech speaker for Windows: text in, speech out, from any program. It uses the
tiny-voca voice. Nothing leaves the machine.

## Setup

    uv sync

The first `uv sync` needs internet for the Python libraries. After that, talkback runs offline.

The voice model is in `models/tiny-voca/`. `tiny-voca.onnx` was exported from tiny-voca's
`weights/tiny-voca.pt` with `python -m tiny_voca.export`; `phonemizer/` is its
`weights/phonemizer/`, unchanged.

## Use

From the command line (`uv run talkback`, or `.venv\Scripts\talkback.exe` from any folder):

    talkback                                       # start the icon, say nothing
    talkback "Hello there"
    Get-Content notes.md | talkback                # reads stdin, as UTF-8
    talkback "Hello" --voice female --speed 1.5    # speed 0.5 to 2.0
    talkback --stop                                # stop the current speech
    talkback --quit                                # end the background process

`python -m talkback` does the same. From Python:

    from talkback.client import say, stop, quit_background

    say("Hello there")
    say("Hello", voice="female", speed=1.5)
    stop()

Both return at once. A background process keeps the model loaded and speaks; it starts by itself,
and ends on `--quit` or after 2 idle hours. Left Ctrl stops the speech. New text replaces the text
being spoken. Restart the background process after editing settings or code.

## The icon

While the background process runs, a loudspeaker sits by the clock (Windows may put it under the
^ arrow): grey is quiet, green is speaking. It appears with `talkback` alone,
or with the first speech.

To hear text from any program, copy it, then left-click the icon. Click again to stop. The
clipboard is read only at that click and is not changed; the voice and speed are those of the
last message. To end the process, right-click the icon and choose Quit. The next text starts it
again.

## Voice and speed

Choose them in the icon's menu (Voice, Speed), or without speaking:

    talkback --save --voice female --speed 1.5    # either one alone is fine

From Python: `save_choice(voice="female", speed=1.5)`. The choice is kept in the file `choice`
and applies from the next sentence, also in the middle of speech. It is used for every text,
unless a caller names a voice or speed for that one text. Until you choose, `settings.toml`
decides.

## What is not said

Code blocks and tables. Where no sentence introduces one, it says that there is code or a table
on screen. Text between `<silent>` and `</silent>` is never said; without the closing tag, the
rest of the text is silent.

`settings.toml` holds the default voice, the speed, the stop key and the log switch.
The log is off by default: recent lines, failures included, stay in memory and nothing is written.
With `log = true`, `log/YYYY-MM-DD.jsonl` holds one line per action (UTC), with counts but never
the text itself.

## Code style

- Pure core, IO at the edges: every event goes through one function,
  `update(state, action) -> (new_state, effects)`.
- Fully typed Python, clean under `ruff` and `ty`.
- Written to be ported to Rust: the core maps onto enums and `match`; the edges would be rewritten
  with Rust libraries.

The full rules are in `CLAUDE.md`.

## Credits

- [tiny-voca](https://github.com/n4ze3m/tiny-voca), Apache-2.0 (`LICENSE-tiny-voca`): the voice
  model, and the sentence splitting in `talkback/text.py` and `talkback/core.py`, ported from
  its `infer.py`.
- [dizione](https://github.com/n4ze3m/dizione), Apache-2.0, commit
  `8cd889e4de7be6bd1dd2e6891344a0729fa14dd4`, in `vendor/dizione` (modules and tables
  unchanged, command line tool left out). Its data is built from CMUdict and the Wikipedia
  Homograph Data.
- Pronunciation data: `models/tiny-voca/phonemizer/LICENSE.cmudict` (Carnegie Mellon University)
  and `LICENSE.homograph-data` (Apache-2.0).

## License

MIT for the talkback code (see `LICENSE`). The voice model, the pronunciation code and its data keep
their own licences, listed under Credits.
