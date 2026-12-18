"""Runs HttpTransport on a QThread so the GUI stays responsive."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterable, Optional

from PySide6.QtCore import QThread, Signal

from server import ChainedProvider, HttpTransport, LoaderEvent, StaticDirectoryProvider
from server.interfaces import PayloadProvider, Resource
from server.providers import _EXPLICIT_TYPES


class _SingleFileProvider(PayloadProvider):
    """Serves one specific file on disk under a fixed URL path."""

    def __init__(self, file_path: Path, url_name: str) -> None:
        self._file = file_path
        self._name = url_name

    def list_paths(self) -> Iterable[str]:
        if self._file.exists():
            yield self._name

    def resolve(self, path: str) -> Optional[Resource]:
        if path != self._name or not self._file.exists():
            return None
        suffix = self._file.suffix.lower()
        if suffix in _EXPLICIT_TYPES:
            content_type, headers = _EXPLICIT_TYPES[suffix]
        else:
            import mimetypes
            guessed, _ = mimetypes.guess_type(self._file.name)
            content_type = guessed or "application/octet-stream"
            headers = ()
        return Resource(body=self._file.read_bytes(), content_type=content_type, headers=tuple(headers))


def _make_provider(
    user_root: Path,
    payload_path: Optional[Path] = None,
) -> ChainedProvider:
    """Return a provider chain.

    Priority order:
    1. Explicit payload selection (Browse…) if provided
    2. payload.bin from the exe directory (auto-detect)
    3. Bundled web assets from sys._MEIPASS/web (frozen) or user_root (source)
    """
    providers = []

    if payload_path is not None:
        providers.append(_SingleFileProvider(payload_path, "payload.bin"))

    if getattr(sys, "frozen", False):
        bundled_web = Path(sys._MEIPASS) / "web"
        providers.append(StaticDirectoryProvider(user_root, max_depth=0))
        providers.append(StaticDirectoryProvider(bundled_web))
    else:
        providers.append(StaticDirectoryProvider(user_root))

    return ChainedProvider(*providers)


class ServerThread(QThread):
    event_received = Signal(object)   # LoaderEvent
    url_ready = Signal(str)

    def __init__(
        self,
        user_root: Path,
        host: str = "0.0.0.0",
        port: int = 8080,
        payload_path: Optional[Path] = None,
    ) -> None:
        super().__init__()
        self._user_root = user_root
        self._host = host
        self._port = port
        self._payload_path = payload_path
        self._transport: HttpTransport | None = None

    def run(self) -> None:
        provider = _make_provider(self._user_root, self._payload_path)
        self._transport = HttpTransport(provider, host=self._host, port=self._port)
        self._transport.subscribe(self._on_event)
        self._transport.start()
        self.url_ready.emit(self._transport.url_for_console())
        self.exec()
        self._transport.stop()

    def _on_event(self, event: LoaderEvent) -> None:
        self.event_received.emit(event)

    def stop_server(self) -> None:
        self.quit()
