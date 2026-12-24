# talkback

Reads Claude Code's final reply aloud on Windows, offline, with the tiny-voca voice.

## Setup

    uv sync

Model files go in `models/tiny-voca/` (not in git):

- `tiny-voca.onnx`, `tiny-voca.json`: made from `weights/tiny-voca.pt` with
  `python -m tiny_voca.export --checkpoint tiny-voca.pt --output tiny-voca.onnx`
  (needs torch and onnx; run it in a throwaway container).
- `phonemizer/`: tiny-voca's `weights/phonemizer/`.

## Use

Speech is on while the flag file `~/.claude/speech-enabled` exists. The file may hold `male` or
`female` and a speed from 0.5 to 2.0, in any order (`female 1.5`); a change applies from the next
reply. `TALKBACK_FLAG` names another flag file.

Stop hook command (the background process starts by itself):

    <folder>\.venv\Scripts\python.exe -m talkback.hook

    python -m talkback.hook --stop    stop the current speech
    python -m talkback.hook --quit    end the background process (after editing settings or code)

Left Ctrl stops the speech. A new reply replaces the one being spoken. The process exits when
the flag file is gone or after 2 idle hours.

## What is not said

Code blocks and tables. Where no sentence introduces one, it says that there is code or a table
on screen. Text between `<silent>` and `</silent>` is never said; without the closing tag, the
rest of the reply is silent.

`settings.toml` holds the default voice, the speed, the stop key and the log switch.
The log is off by default: recent lines, failures included, stay in memory and nothing is written.
With `log = true`, `log/YYYY-MM-DD.jsonl` holds one line per action (UTC), with counts but never
the reply text.

## Credits

- [tiny-voca](https://github.com/n4ze3m/tiny-voca), Apache-2.0 (`LICENSE-tiny-voca`): the voice
  model, and the sentence splitting in `talkback/text.py` and `talkback/core.py`, ported from
  its `infer.py`.
- [dizione](https://github.com/n4ze3m/dizione), Apache-2.0, commit
  `8cd889e4de7be6bd1dd2e6891344a0729fa14dd4`, in `vendor/dizione` (modules and tables
  unchanged, command line tool left out). Its data is built from CMUdict and the Wikipedia
  Homograph Data.
