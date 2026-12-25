"""Command line: python -m talkback "Hello there" """

import argparse
import sys

from talkback.client import quit_background, save_choice, say, start_background, stop


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="talkback", description="Say text aloud, offline."
    )
    parser.add_argument(
        "text",
        nargs="?",
        help="read from stdin when piped; with neither, only start the icon",
    )
    parser.add_argument("--voice", choices=("male", "female"), default="")
    parser.add_argument("--speed", type=float, help="0.5 to 2.0")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--stop", action="store_true", help="stop the current speech")
    action.add_argument(
        "--quit", action="store_true", help="end the background process"
    )
    action.add_argument(
        "--save", action="store_true", help="keep --voice and --speed; say nothing"
    )
    args = parser.parse_args()
    if args.save and not args.voice and args.speed is None:
        parser.error("--save needs --voice or --speed")
    if args.save:
        save_choice(args.voice, args.speed)
    elif args.stop:
        stop()
    elif args.quit:
        quit_background()
    elif args.text is None and sys.stdin.isatty():
        start_background()
        print("talkback is running. Look for the icon by the clock.")
    else:
        text = args.text
        if text is None:
            text = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
        say(text, args.voice, args.speed)


if __name__ == "__main__":
    main()
