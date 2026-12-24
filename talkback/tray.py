"""The icon by the clock: draw it, show it, post what was clicked. No logic here."""

import queue
import time
from functools import partial

import pystray
from PIL import Image, ImageDraw

from talkback.core import Action, ChoiceMade, Gender, QuitAsked, ReadAsked

READY_SECONDS = 2.0
TOOLTIP = "talkback - click to read copied text"
SPEEDS = (1.0, 1.25, 1.5, 1.75, 2.0)


def draw_icon(speaking: bool) -> Image.Image:
    """A loudspeaker: grey quiet, green speaking."""
    colour = (40, 190, 80) if speaking else (160, 160, 160)
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 21, 14, 42), fill=colour)  # back
    draw.polygon(((12, 21), (31, 4), (31, 59), (12, 42)), fill=colour)  # cone
    draw.arc((21, 17, 50, 46), start=-55, end=55, fill=colour, width=7)  # near wave
    draw.arc((6, 2, 63, 61), start=-55, end=55, fill=colour, width=7)  # far wave
    return image


def post_quit(actions: queue.Queue[Action], icon: object, item: object) -> None:
    actions.put(QuitAsked())


def post_read(actions: queue.Queue[Action], icon: object, item: object) -> None:
    actions.put(ReadAsked(time.perf_counter()))


def post_choice(
    actions: queue.Queue[Action],
    voice: Gender | None,
    speed: float | None,
    icon: object,
    item: object,
) -> None:
    actions.put(ChoiceMade(voice, speed))


def marked(mark: bool, item: object) -> bool:
    return mark


def choice_item(
    label: str,
    actions: queue.Queue[Action],
    voice: Gender | None,
    speed: float | None,
    mark: bool,
) -> pystray.MenuItem:
    post = partial(post_choice, actions, voice, speed)
    return pystray.MenuItem(label, post, checked=partial(marked, mark), radio=True)


def build_menu(
    actions: queue.Queue[Action], hint: str, voice: Gender, speed: float
) -> pystray.Menu:
    voices = (
        choice_item("Male", actions, "male", None, voice == "male"),
        choice_item("Female", actions, "female", None, voice == "female"),
    )
    speeds = (
        choice_item(str(value), actions, None, value, value == speed)
        for value in sorted({*SPEEDS, speed})  # the current one always has a mark
    )
    return pystray.Menu(
        pystray.MenuItem(hint, None, enabled=False),
        pystray.MenuItem(  # default: a left click runs it
            "Read copied text / stop", partial(post_read, actions), default=True
        ),
        pystray.MenuItem("Voice", pystray.Menu(*voices)),
        pystray.MenuItem("Speed", pystray.Menu(*speeds)),
        pystray.MenuItem("Quit", partial(post_quit, actions)),
    )


def open_tray(menu: pystray.Menu, speaking: bool) -> pystray.Icon:
    """Show the icon. It runs on its own thread until close_tray."""
    icon = pystray.Icon("talkback", draw_icon(speaking), TOOLTIP, menu)
    icon.run_detached()
    return icon


def show_menu(icon: pystray.Icon, menu: pystray.Menu) -> None:
    icon.menu = menu


def show_speaking(icon: pystray.Icon, speaking: bool) -> None:
    icon.icon = draw_icon(speaking)


def notify(icon: pystray.Icon, message: str) -> None:
    icon.notify(message, "talkback")


def close_tray(icon: pystray.Icon) -> None:
    """Wait until it shows: a stop before that is lost and the process hangs."""
    deadline = time.monotonic() + READY_SECONDS
    while not icon.visible and time.monotonic() < deadline:
        time.sleep(0.01)
    icon.stop()
