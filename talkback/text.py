"""Markdown -> the sentences to say. Pure.

`finished`, `sentences`, `shorter` and their patterns come from tiny-voca's
`infer.py` (Apache-2.0, see LICENSE-tiny-voca).
"""

import re

CODE_ON_SCREEN = "There's some code on screen."
TABLE_ON_SCREEN = "There's a table on screen."
FIRST_LIMIT = 60  # a longer first sentence is cut, so that sound starts sooner
FIRST_MINIMUM = 15

# From tiny-voca
_SPACE = re.compile("[\\s" + chr(0xFEFF) + "]+")
_SENTENCE_END = re.compile(
    r"""(?:(?<=[.!?…])|(?<=[.!?…]["')\]]))\s+(?=["'(\[]?[A-Z0-9])"""
)
_NOT_AN_END = re.compile(
    r"(?:\b(?:mr|mrs|ms|dr|prof|sr|jr|st|vs|etc|no|inc|ltd|co|e\.g|i\.e|a\.m|p\.m)"
    r"|\b[A-Z])\.$",
    re.IGNORECASE | re.ASCII,
)
_CLAUSE_END = re.compile(r"(?<=[,;:—])\s+")
_TEXT_END = re.compile("[\\s" + chr(0xFEFF) + "]+$")
_CLOSING = "\"'”’)]»"

# What must be seen to find the <silent> tags: a tag inside code is ordinary text.
_TAGS = re.compile(
    r"(?P<fence>^[ \t>]*(?P<mark>`{3,}|~{3,})[^`\n]*$[\s\S]*?"
    r"(?:^[ \t>]*(?P=mark)[^\n]*|\Z))"
    r"|(?P<code>(?P<tick>`+)[^\n]*?(?P=tick))"
    r"|(?P<open><silent>)|(?P<close></silent>)",
    re.MULTILINE,
)

_QUOTE = re.compile(r"^(?:\s{0,3}>\s?)+")
_FENCE = re.compile(r"\s*(`{3,}|~{3,})[^`]*$")
_DIVIDER = re.compile(r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
_RULE = re.compile(r"\s*(?:[-*_]\s*){3,}$")
_HEADING = re.compile(r"\s{0,3}#{1,6}\s+")
_ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?")

_CODE = re.compile(r"(`+)(.+?)\1")
_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_URL = re.compile(r"""<?https?://[^\s<>)\]]*[^\s<>)\].,;:!?'"]>?""")
_EMPHASIS = (
    re.compile(r"(\*\*|~~)(?=\S)(.+?)(?<=\S)\1"),
    re.compile(r"(?<!\w)(__)(?=\S)(.+?)(?<=\S)__(?!\w)"),
    re.compile(r"(?<![\w*])(\*)(?=\S)(.+?)(?<=\S)\*(?![\w*])"),
    re.compile(r"(?<!\w)(_)(?=\S)(.+?)(?<=\S)_(?!\w)"),
)
# Marks inside code are hidden from the emphasis and link patterns.
_HIDE = str.maketrans("_*~[]", "\ue000\ue001\ue002\ue003\ue004")
_SHOW = str.maketrans("\ue000\ue001\ue002\ue003\ue004", "_*~[]")
_EXTENSIONS = (
    "py|js|mjs|ts|tsx|jsx|json|jsonl|toml|yaml|yml|md|txt|log|ini|cfg|csv|tsv|xml|"
    "html|css|sh|ps1|bat|exe|dll|lock|rs|go|c|h|cpp|java|sql|onnx|pt|npz|wav|mp3|"
    "png|jpg|jpeg|gif|svg|pdf|zip"
)
_FILE = re.compile(
    rf"(?<![\w.-])\.?(?:[\w-]+\.)+(?:{_EXTENSIONS})(?![\w-])|(?<!\S)\.(?=[a-z]{{2}})",
    re.IGNORECASE,
)
_CUT = re.compile(r"[,;:](?=\s)|\s*[—–]\s*|\s-\s")


def finished(text: str) -> str:
    """`text` with a full stop added when it ends without a mark."""
    body = _TEXT_END.sub("", text)
    if not body:
        return text
    last = _SPACE.split(body)[-1]
    if any(char.isalnum() for char in last):
        marked = last.rstrip(_CLOSING)[-1:] in tuple(".!?…,;:")
    else:
        marked = any(char in ".!?…" for char in last) or last in (",", ";", ":")
    return text if marked else body + "."


def sentences(text: str) -> list[str]:
    """No break after a title or an initial, or inside a number."""
    parts: list[str] = []
    current = ""
    for piece in _SENTENCE_END.split(_SPACE.sub(" ", text).strip()):
        current = f"{current} {piece}" if current else piece
        if not _NOT_AN_END.search(current):
            parts.append(current)
            current = ""
    if current:
        parts.append(current)
    return [part for part in parts if any(char.isalnum() for char in part)]


def shorter(text: str) -> list[str]:
    """Cut after commas and the like, else in two between words. [] for one word."""
    pieces = _CLAUSE_END.split(text)
    if len(pieces) > 1:
        return pieces
    words = text.split(" ")
    if len(words) < 2:
        return []
    half = (len(words) + 1) // 2
    return [" ".join(words[:half]), " ".join(words[half:])]


def drop_silent(markdown: str) -> str:
    """Remove <silent>...</silent>. Without a closing tag, the rest goes too."""
    kept: list[str] = []
    start = 0
    silent = False
    for found in _TAGS.finditer(markdown):
        tag = found.lastgroup
        if tag not in ("open", "close"):
            continue
        if not silent:
            kept.append(markdown[start : found.start()])
        silent = tag == "open"
        start = found.end()
    if not silent:
        kept.append(markdown[start:])
    return "".join(kept)


def table_starts(lines: list[str], at: int) -> bool:
    if lines[at].lstrip().startswith("|"):
        return True
    below = lines[at + 1] if at + 1 < len(lines) else ""
    return "|" in lines[at] and "|" in below and _DIVIDER.match(below) is not None


def table_end(lines: list[str], at: int) -> int:
    while at < len(lines) and "|" in lines[at]:
        at += 1
    return at


def fence_end(lines: list[str], at: int, mark: str) -> int:
    at += 1
    while at < len(lines) and not lines[at].lstrip().startswith(mark):
        at += 1
    return at + 1


def blocks(markdown: str) -> list[str]:
    """Paragraphs, list items and headings; code and tables are left out."""
    lines = [_QUOTE.sub("", line) for line in markdown.splitlines()]
    found: list[str] = []
    current = ""
    introduced = False  # the last line that was not blank was prose
    at = 0
    while at < len(lines):
        line = lines[at]
        fence = _FENCE.match(line)
        if fence or table_starts(lines, at):
            found.append(current)
            current = ""
            if not introduced:
                found.append(CODE_ON_SCREEN if fence else TABLE_ON_SCREEN)
            at = fence_end(lines, at, fence[1]) if fence else table_end(lines, at)
            introduced = False
            continue
        at += 1
        heading = _HEADING.match(line)
        item = _ITEM.match(line)
        if not line.strip():
            found.append(current)
            current = ""
        elif _RULE.match(line):
            found.append(current)
            current = ""
            introduced = False
        elif heading:
            found.extend((current, line[heading.end() :].rstrip(" #")))
            current = ""
            introduced = False
        elif item:
            found.append(current)
            current = line[item.end() :]
            introduced = True
        else:
            current = f"{current} {line.strip()}" if current else line.strip()
            introduced = True
    found.append(current)
    return [block for block in found if block]


def last_part(word: str) -> str:
    """A path is reduced to its last part."""
    if "/" not in word and "\\" not in word:
        return word
    return re.split(r"[/\\]", word.rstrip("/\\"))[-1] or word


def say_code(found: re.Match[str]) -> str:
    words = _URL.sub("a link", found[2]).split()
    return " ".join(last_part(word) for word in words).translate(_HIDE)


def say_file(found: re.Match[str]) -> str:
    return found[0].replace(".", " dot ")


def plain(block: str) -> str:
    """One block without its markdown, with links and file names made sayable."""
    text = _CODE.sub(say_code, block)
    text = _LINK.sub(r"\1", text)
    text = _URL.sub("a link", text)
    for pattern in _EMPHASIS:
        text = pattern.sub(r"\2", text)
    return _FILE.sub(say_file, text.translate(_SHOW)).strip()


def cut_first(parts: tuple[str, ...]) -> tuple[str, ...]:
    if not parts or len(parts[0]) <= FIRST_LIMIT:
        return parts
    for mark in _CUT.finditer(parts[0]):
        head, tail = parts[0][: mark.end()].strip(), parts[0][mark.end() :].strip()
        if mark.start() >= FIRST_MINIMUM and tail:
            return (head, tail, *parts[1:])
    return parts


def spoken(markdown: str) -> tuple[str, ...]:
    parts: list[str] = []
    for block in blocks(drop_silent(markdown)):
        parts.extend(sentences(finished(plain(block))))
    return cut_first(tuple(parts))
