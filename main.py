"""PyInstaller entry point (absolute imports, no package context needed)."""

import argparse
import sys

from gui.app import run


def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="PSFree Lapse Loader")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8080)
    return p.parse_args()


if __name__ == "__main__":
    args = _parse()
    raise SystemExit(run(host=args.host, port=args.port))
