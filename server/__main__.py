"""Drop-in replacement for ``python -m http.server 8080`` scoped to the loader.

Behaviour is intentionally equivalent to the README's self-host instructions;
the point of this module is to prove the interfaces wire up end-to-end
without a GUI.
"""

from __future__ import annotations

import argparse
import signal
import sys
import threading
from pathlib import Path

from .interfaces import LoaderEvent, LoaderEventKind
from .providers import StaticDirectoryProvider
from .transports import HttpTransport


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Directory containing index.html, bundle.js, payload.bin, etc.",
    )
    return parser.parse_args(argv)


def _print_event(event: LoaderEvent) -> None:
    prefix = {
        LoaderEventKind.STARTED: "[*]",
        LoaderEventKind.LOADER_REQUESTED: "[>]",
        LoaderEventKind.LOADER_SERVED: "[+]",
        LoaderEventKind.BINLOADER_HINT: "[!]",
        LoaderEventKind.ERROR: "[x]",
        LoaderEventKind.STOPPED: "[*]",
    }[event.kind]
    addr = f" {event.remote_addr}" if event.remote_addr else ""
    print(f"{prefix}{addr} {event.kind.value}: {event.detail}", flush=True)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    provider = StaticDirectoryProvider(args.root)
    transport = HttpTransport(provider, host=args.host, port=args.port)
    transport.subscribe(_print_event)

    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    transport.start()
    print(f"Open on your PS browser: {transport.url_for_console()}", flush=True)
    try:
        stop.wait()
    finally:
        transport.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
