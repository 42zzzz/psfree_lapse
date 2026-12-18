"""Default ``Transport`` implementations."""

from __future__ import annotations

import socket
import subprocess
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import List, Optional
from urllib.parse import unquote, urlsplit

from .interfaces import EventSink, LoaderEvent, LoaderEventKind, PayloadProvider, Transport


_BINLOADER_HINT_PATHS = frozenset({"payload.bin"})
_LOADER_PATHS = frozenset({"", "index.html"})


class HttpTransport(Transport):
    """Serves a ``PayloadProvider`` over HTTP using stdlib primitives.

    Behavioral parity with ``python -m http.server`` for the PS console flow:
    GET only, no directory listing, no caching headers except those the
    provider attaches explicitly.
    """

    def __init__(
        self,
        provider: PayloadProvider,
        host: str = "0.0.0.0",
        port: int = 8080,
    ) -> None:
        self._provider = provider
        self._host = host
        self._port = port
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._sinks: List[EventSink] = []

    def subscribe(self, sink: EventSink) -> None:
        self._sinks.append(sink)

    def _emit(self, event: LoaderEvent) -> None:
        for sink in self._sinks:
            try:
                sink(event)
            except Exception:  # noqa: BLE001 — sinks must not break the server
                pass

    def start(self) -> None:
        if self._server is not None:
            raise RuntimeError("transport already started")
        transport = self
        provider = self._provider

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"  # PS4 WebKit rejects HTTP/1.1

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                transport._emit(
                    LoaderEvent(
                        kind=LoaderEventKind.LOADER_REQUESTED,
                        detail=format % args,
                        remote_addr=self.client_address[0],
                    )
                )

            def log_error(self, format: str, *args) -> None:  # noqa: A002
                transport._emit(
                    LoaderEvent(
                        kind=LoaderEventKind.ERROR,
                        detail=format % args,
                        remote_addr=self.client_address[0],
                    )
                )

            def do_GET(self) -> None:  # noqa: N802
                path = unquote(urlsplit(self.path).path).lstrip("/")
                resource = provider.resolve(path)
                if resource is None:
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", resource.content_type)
                self.send_header("Content-Length", str(len(resource.body)))
                for name, value in resource.headers:
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(resource.body)
                if path in _LOADER_PATHS:
                    transport._emit(
                        LoaderEvent(
                            kind=LoaderEventKind.LOADER_SERVED,
                            detail=path or "index.html",
                            remote_addr=self.client_address[0],
                        )
                    )
                elif path in _BINLOADER_HINT_PATHS:
                    transport._emit(
                        LoaderEvent(
                            kind=LoaderEventKind.BINLOADER_HINT,
                            detail=path,
                            remote_addr=self.client_address[0],
                        )
                    )

        self._server = ThreadingHTTPServer((self._host, self._port), Handler)
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            name="psfree-http",
            daemon=True,
        )
        self._thread.start()
        self._emit(LoaderEvent(kind=LoaderEventKind.STARTED, detail=self.url_for_console()))
        fw_ok = _ensure_firewall_rule(self._port)
        if not fw_ok:
            self._emit(LoaderEvent(
                kind=LoaderEventKind.ERROR,
                detail=(
                    "Windows Firewall: could not add inbound rule for port "
                    f"{self._port}. If the PS4 cannot connect, run as Administrator "
                    "or manually allow this app in Windows Defender Firewall."
                ),
            ))

    def stop(self) -> None:
        if self._server is None:
            return
        self._server.shutdown()
        self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._server = None
        self._thread = None
        self._emit(LoaderEvent(kind=LoaderEventKind.STOPPED))

    def url_for_console(self) -> str:
        host = self._host
        if host in ("0.0.0.0", "", "::"):
            host = _best_lan_ip() or "127.0.0.1"
        return f"http://{host}:{self._port}/index.html"


def _ensure_firewall_rule(port: int) -> bool:
    """Add a Windows Firewall inbound allow rule for ``port`` if not present.

    No-ops silently on non-Windows. Returns True if the rule was successfully
    confirmed or added, False on failure (caller may warn the user).
    """
    if sys.platform != "win32":
        return True
    rule_name = f"PSFree_Lapse_TCP_{port}"
    try:
        # Check if rule already exists
        check = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", f"name={rule_name}"],
            capture_output=True, text=True, timeout=5,
        )
        if "No rules match" not in check.stdout and check.returncode == 0:
            return True  # rule exists
        # Add the rule
        result = subprocess.run(
            [
                "netsh", "advfirewall", "firewall", "add", "rule",
                f"name={rule_name}",
                "dir=in",
                "action=allow",
                "protocol=TCP",
                f"localport={port}",
                "profile=private,domain",
            ],
            capture_output=True, text=True, timeout=5,
        )
        return result.returncode == 0
    except Exception:
        return False


def _best_lan_ip() -> Optional[str]:
    """Best-effort LAN IP so the URL printed to the user is reachable by the console.

    Uses the connect-to-unroutable trick — no packets are actually sent.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))
            return probe.getsockname()[0]
    except OSError:
        return None
