"""Command line entry point: ``uv run food-inflation <command>``."""

from __future__ import annotations

import argparse
import logging

from food_inflation.config import Settings, load_settings

log = logging.getLogger("food_inflation")


def cmd_paths(settings: Settings) -> None:
    lh = settings.lakehouse
    print(f"Lakehouse root : {lh.python_root}")
    print(f"Raw files      : {lh.python_root / 'Files' / 'raw'}")
    print(f"Delta tables   : {lh.python_root / 'Tables'}")
    print(f"Start month    : {settings.start_month:%Y-%m}")


COMMANDS = {
    "paths": cmd_paths,
}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="food-inflation", description=__doc__)
    parser.add_argument("command", choices=sorted(COMMANDS))
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    COMMANDS[args.command](load_settings())


if __name__ == "__main__":
    main()
