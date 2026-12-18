"""Thin interfaces decoupling payload-fetching from transport.

A ``PayloadProvider`` resolves a request path (e.g. ``/bundle.js``) to bytes
plus a content type. A ``Transport`` exposes those bytes to the PS console
over some protocol (HTTP today; could be WebSocket, QUIC, or an embedded
server inside a packaged GUI tomorrow).

Keeping these small and dependency-free is intentional — a future GUI wraps
them rather than inheriting the stdlib ``http.server`` surface.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Iterable, Optional


@dataclass(frozen=True)
class Resource:
    """A single payload resource returned by a ``PayloadProvider``."""

    body: bytes
    content_type: str
    # Extra headers the transport should pass through verbatim (e.g.
    # ``Cache-Control`` for ``ps4jb.cache``). Keep flat; no middleware chain.
    headers: tuple[tuple[str, str], ...] = ()


class PayloadProvider(ABC):
    """Resolves request paths to payload bytes."""

    @abstractmethod
    def list_paths(self) -> Iterable[str]:
        """Paths this provider can serve, relative to the loader root."""

    @abstractmethod
    def resolve(self, path: str) -> Optional[Resource]:
        """Return the resource for ``path`` or ``None`` if unknown.

        ``path`` is the URL path as received, with the leading ``/`` stripped
        and percent-decoded. Providers must treat it as untrusted input and
        reject traversal attempts.
        """


class LoaderEventKind(str, Enum):
    """Events a ``Transport`` may emit so a GUI can report progress."""

    STARTED = "started"            # transport bound to host:port
    LOADER_REQUESTED = "requested"  # console fetched index.html
    LOADER_SERVED = "served"        # response fully sent
    BINLOADER_HINT = "binloader"    # bundle.js fetched payload.bin (exploit running)
    ERROR = "error"
    STOPPED = "stopped"


@dataclass(frozen=True)
class LoaderEvent:
    kind: LoaderEventKind
    # Free-form context; stringly-typed on purpose so the interface stays flat.
    detail: str = ""
    remote_addr: Optional[str] = None


EventSink = Callable[[LoaderEvent], None]


class Transport(ABC):
    """Serves a ``PayloadProvider`` to the console."""

    @abstractmethod
    def start(self) -> None:
        """Begin accepting requests. Must not block."""

    @abstractmethod
    def stop(self) -> None:
        """Stop accepting requests and release the socket."""

    @abstractmethod
    def url_for_console(self) -> str:
        """URL the PS console should navigate to (e.g. ``http://192.168.1.5:8080/index.html``)."""

    @abstractmethod
    def subscribe(self, sink: EventSink) -> None:
        """Register a callback for lifecycle events. Order of delivery matches order of emission."""
