"""Loader-serving scaffolding.

Thin interfaces (``PayloadProvider``, ``Transport``) so a future desktop
executable (Electron/Tauri/PySide) can reuse the serving logic without
reimplementing it. See ``docs/ROADMAP.md``.
"""

from .interfaces import (
    LoaderEvent,
    LoaderEventKind,
    PayloadProvider,
    Resource,
    Transport,
)
from .providers import ChainedProvider, StaticDirectoryProvider
from .transports import HttpTransport

__all__ = [
    "ChainedProvider",
    "HttpTransport",
    "LoaderEvent",
    "LoaderEventKind",
    "PayloadProvider",
    "Resource",
    "StaticDirectoryProvider",
    "Transport",
]
