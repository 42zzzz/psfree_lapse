"""Default ``PayloadProvider`` implementations."""

from __future__ import annotations

import mimetypes
import os
from pathlib import Path
from typing import Iterable, Optional

from .interfaces import PayloadProvider, Resource


_EXPLICIT_TYPES = {
    ".cache": ("text/cache-manifest", (("Cache-Control", "no-cache"),)),
    ".bin": ("application/octet-stream", ()),
    ".mjs": ("application/javascript", ()),
}

_EXCLUDED_DIRS = frozenset({"__pycache__"})


def _is_hidden(parts: tuple[str, ...]) -> bool:
    return any(p.startswith(".") or p in _EXCLUDED_DIRS for p in parts)


class StaticDirectoryProvider(PayloadProvider):
    """Serves files from a directory on disk.

    Equivalent in spirit to ``python -m http.server`` but exposed through the
    ``PayloadProvider`` surface so a GUI can swap it for an in-memory or
    embedded-asset provider without changing the transport.
    """

    def __init__(self, root: os.PathLike[str] | str, max_depth: int = -1) -> None:
        resolved = Path(root).resolve(strict=True)
        if not resolved.is_dir():
            raise NotADirectoryError(resolved)
        self._root = resolved
        self._max_depth = max_depth  # -1 = unlimited; 0 = root files only

    @property
    def root(self) -> Path:
        return self._root

    def list_paths(self) -> Iterable[str]:
        for entry in self._root.rglob("*"):
            if not entry.is_file():
                continue
            rel = entry.relative_to(self._root)
            if _is_hidden(rel.parts):
                continue
            if self._max_depth >= 0 and len(rel.parts) - 1 > self._max_depth:
                continue
            yield rel.as_posix()

    def resolve(self, path: str) -> Optional[Resource]:
        if not path or path.endswith("/"):
            path = (path + "index.html") if path else "index.html"
        candidate = (self._root / path).resolve()
        try:
            rel = candidate.relative_to(self._root)
        except ValueError:
            return None
        if _is_hidden(rel.parts):
            return None
        if self._max_depth >= 0 and len(rel.parts) - 1 > self._max_depth:
            return None
        if not candidate.is_file():
            return None
        suffix = candidate.suffix.lower()
        if suffix in _EXPLICIT_TYPES:
            content_type, headers = _EXPLICIT_TYPES[suffix]
        else:
            guessed, _ = mimetypes.guess_type(candidate.name)
            content_type = guessed or "application/octet-stream"
            headers = ()
        return Resource(body=candidate.read_bytes(), content_type=content_type, headers=headers)


class ChainedProvider(PayloadProvider):
    """Tries each provider in order; returns the first non-None result.

    Used by the bundled GUI executable to serve web assets from the PyInstaller
    ``_internal/`` directory (``sys._MEIPASS``) while picking up user-provided
    files (e.g. ``payload.bin``) from alongside the executable.
    """

    def __init__(self, *providers: PayloadProvider) -> None:
        self._providers = providers

    def list_paths(self) -> Iterable[str]:
        seen: set[str] = set()
        for provider in self._providers:
            for path in provider.list_paths():
                if path not in seen:
                    seen.add(path)
                    yield path

    def resolve(self, path: str) -> Optional[Resource]:
        for provider in self._providers:
            result = provider.resolve(path)
            if result is not None:
                return result
        return None
