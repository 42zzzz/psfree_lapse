"""Main window for the PSFree Lapse loader GUI."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QClipboard, QColor, QFont, QPalette, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStatusBar,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from server import LoaderEvent, LoaderEventKind

from .server_thread import ServerThread


# ── colours matching the web UI palette ──────────────────────────────────────
BG       = "#252526"
BG_PANEL = "#1e1e1e"
FG       = "#cccccc"
FG_DIM   = "#888888"
ACCENT   = "#007acc"
GREEN    = "#4ec9b0"
ORANGE   = "#ce9178"
RED      = "#f44747"
BORDER   = "#3c3c3c"

_EVENT_COLORS = {
    LoaderEventKind.STARTED:          ACCENT,
    LoaderEventKind.LOADER_REQUESTED: FG_DIM,
    LoaderEventKind.LOADER_SERVED:    GREEN,
    LoaderEventKind.BINLOADER_HINT:   ORANGE,
    LoaderEventKind.ERROR:            RED,
    LoaderEventKind.STOPPED:          FG_DIM,
}

_STATUS_TEXT = {
    LoaderEventKind.STARTED:          "Waiting for console…",
    LoaderEventKind.LOADER_REQUESTED: "Console connected",
    LoaderEventKind.LOADER_SERVED:    "Loader delivered — exploit starting",
    LoaderEventKind.BINLOADER_HINT:   "Payload fetched — exploit running",
    LoaderEventKind.STOPPED:          "Server stopped",
    LoaderEventKind.ERROR:            "Error — see log",
}


def _root_dir() -> Path:
    """User-writable dir: exe folder when bundled, repo root from source."""
    if getattr(sys, "frozen", False):
        # sys.executable is reliable in --onedir; resolve() follows symlinks
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _apply_dark_palette(app: QApplication) -> None:
    palette = QPalette()
    for role, hex_color in [
        (QPalette.Window,          BG),
        (QPalette.WindowText,      FG),
        (QPalette.Base,            BG_PANEL),
        (QPalette.AlternateBase,   BG),
        (QPalette.Text,            FG),
        (QPalette.BrightText,      "#ffffff"),
        (QPalette.Button,          BG),
        (QPalette.ButtonText,      FG),
        (QPalette.Highlight,       ACCENT),
        (QPalette.HighlightedText, "#ffffff"),
        (QPalette.PlaceholderText, FG_DIM),
    ]:
        palette.setColor(role, QColor(hex_color))
    app.setPalette(palette)


class MainWindow(QMainWindow):
    def __init__(self, host: str = "0.0.0.0", port: int = 8080) -> None:
        super().__init__()
        self._host = host
        self._port = port
        self._thread: ServerThread | None = None
        self._setup_ui()
        self._start_server()

    # ── UI construction ───────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        self.setWindowTitle("PSFree Lapse — Loader")
        self.setMinimumSize(640, 480)
        self.resize(720, 540)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 16, 16, 8)
        layout.setSpacing(12)

        # ── title ─────────────────────────────────────────────────────────────
        title = QLabel("PSFree + Lapse — PS4 7.00–9.60 Loader")
        title.setAlignment(Qt.AlignCenter)
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)

        # ── URL bar ───────────────────────────────────────────────────────────
        url_frame = QFrame()
        url_frame.setStyleSheet(
            f"QFrame {{ background:{BG_PANEL}; border:1px solid {BORDER}; border-radius:6px; }}"
        )
        url_layout = QHBoxLayout(url_frame)
        url_layout.setContentsMargins(10, 6, 6, 6)
        url_layout.setSpacing(6)

        url_label = QLabel("Console URL:")
        url_label.setStyleSheet(f"color:{FG_DIM}; border:none;")
        url_layout.addWidget(url_label)

        self._url_edit = QLineEdit("Starting server…")
        self._url_edit.setReadOnly(True)
        self._url_edit.setStyleSheet(
            f"QLineEdit {{ background:transparent; color:{ACCENT}; border:none; "
            f"font-weight:bold; font-size:13px; }}"
        )
        url_layout.addWidget(self._url_edit, stretch=1)

        self._copy_btn = QPushButton("Copy")
        self._copy_btn.setFixedWidth(60)
        self._copy_btn.setEnabled(False)
        self._copy_btn.clicked.connect(self._copy_url)
        self._copy_btn.setStyleSheet(
            f"QPushButton {{ background:{ACCENT}; color:#fff; border:none; "
            f"border-radius:4px; padding:4px 8px; }}"
            f"QPushButton:disabled {{ background:#555; color:#888; }}"
            f"QPushButton:hover {{ background:#005a9e; }}"
        )
        url_layout.addWidget(self._copy_btn)

        self._open_btn = QPushButton("Open in browser")
        self._open_btn.setEnabled(False)
        self._open_btn.clicked.connect(self._open_in_browser)
        self._open_btn.setStyleSheet(
            f"QPushButton {{ background:#3c3c3c; color:{FG}; border:none; "
            f"border-radius:4px; padding:4px 10px; }}"
            f"QPushButton:disabled {{ color:#555; }}"
            f"QPushButton:hover {{ background:#4c4c4c; }}"
        )
        url_layout.addWidget(self._open_btn)

        layout.addWidget(url_frame)

        # ── payload.bin row ───────────────────────────────────────────────────
        self._payload_path: Path | None = None
        payload_row = QHBoxLayout()
        payload_row.setSpacing(6)

        self._payload_warn = QLabel()
        self._payload_warn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._payload_warn.setStyleSheet(f"color:{ORANGE}; font-size:12px; padding:4px;")
        payload_row.addWidget(self._payload_warn, stretch=1)

        browse_btn = QPushButton("Browse…")
        browse_btn.setFixedWidth(80)
        browse_btn.setStyleSheet(
            f"QPushButton {{ background:#3c3c3c; color:{FG}; border:none; "
            f"border-radius:4px; padding:4px 8px; }}"
            f"QPushButton:hover {{ background:#4c4c4c; }}"
        )
        browse_btn.clicked.connect(self._browse_payload)
        payload_row.addWidget(browse_btn)

        self._refresh_payload_label()
        layout.addLayout(payload_row)

        # ── log ───────────────────────────────────────────────────────────────
        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setStyleSheet(
            f"QTextEdit {{ background:{BG_PANEL}; color:{FG}; "
            f"border:1px solid {BORDER}; border-radius:6px; }}"
        )
        mono = QFont("Cascadia Code, Consolas, monospace")
        mono.setPointSize(10)
        self._log.setFont(mono)
        layout.addWidget(self._log, stretch=1)

        # ── control row ───────────────────────────────────────────────────────
        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)

        self._toggle_btn = QPushButton("Stop server")
        self._toggle_btn.setStyleSheet(
            f"QPushButton {{ background:#3c3c3c; color:{FG}; border:none; "
            f"border-radius:4px; padding:6px 16px; }}"
            f"QPushButton:hover {{ background:#4c4c4c; }}"
        )
        self._toggle_btn.clicked.connect(self._toggle_server)
        ctrl.addWidget(self._toggle_btn)

        clear_btn = QPushButton("Clear log")
        clear_btn.setStyleSheet(self._toggle_btn.styleSheet())
        clear_btn.clicked.connect(self._log.clear)
        ctrl.addWidget(clear_btn)

        ctrl.addStretch()

        self._status_label = QLabel("Initialising…")
        self._status_label.setStyleSheet(f"color:{FG_DIM}; font-size:12px;")
        ctrl.addWidget(self._status_label)

        layout.addLayout(ctrl)

    # ── server lifecycle ─────────────────────────────────────────────────────

    def _start_server(self) -> None:
        self._thread = ServerThread(
            _root_dir(),
            host=self._host,
            port=self._port,
            payload_path=self._payload_path,
        )
        self._thread.event_received.connect(self._on_event)
        self._thread.url_ready.connect(self._on_url_ready)
        self._thread.start()
        self._toggle_btn.setText("Stop server")

    def _stop_server(self) -> None:
        if self._thread and self._thread.isRunning():
            self._thread.stop_server()
            self._thread.wait(3000)
        self._toggle_btn.setText("Start server")
        self._copy_btn.setEnabled(False)
        self._open_btn.setEnabled(False)
        self._url_edit.setText("Server stopped")

    def _toggle_server(self) -> None:
        if self._thread and self._thread.isRunning():
            self._stop_server()
        else:
            self._start_server()

    # ── slots ─────────────────────────────────────────────────────────────────

    def _on_url_ready(self, url: str) -> None:
        self._url_edit.setText(url)
        self._copy_btn.setEnabled(True)
        self._open_btn.setEnabled(True)
        self._refresh_payload_label()

    def _on_event(self, event: LoaderEvent) -> None:
        color = _EVENT_COLORS.get(event.kind, FG)
        prefix = {
            LoaderEventKind.STARTED:          "[*]",
            LoaderEventKind.LOADER_REQUESTED: "[>]",
            LoaderEventKind.LOADER_SERVED:    "[+]",
            LoaderEventKind.BINLOADER_HINT:   "[!]",
            LoaderEventKind.ERROR:            "[x]",
            LoaderEventKind.STOPPED:          "[*]",
        }[event.kind]
        addr = f" {event.remote_addr}" if event.remote_addr else ""
        line = f"{prefix}{addr} {event.kind.value}: {event.detail}"

        cursor = self._log.textCursor()
        cursor.movePosition(QTextCursor.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        cursor.insertText(line + "\n", fmt)
        self._log.setTextCursor(cursor)
        self._log.ensureCursorVisible()

        if event.kind in _STATUS_TEXT:
            self._status_label.setText(_STATUS_TEXT[event.kind])
            self._status_label.setStyleSheet(f"color:{color}; font-size:12px;")

        if event.kind == LoaderEventKind.BINLOADER_HINT:
            self._status_label.setText("Payload fetched — exploit running ✓")

    def _copy_url(self) -> None:
        QApplication.clipboard().setText(self._url_edit.text())
        self._copy_btn.setText("Copied!")
        QTimer.singleShot(1500, lambda: self._copy_btn.setText("Copy"))

    def _open_in_browser(self) -> None:
        url = self._url_edit.text()
        if url.startswith("http"):
            if sys.platform == "win32":
                subprocess.Popen(["start", url], shell=True)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", url])
            else:
                subprocess.Popen(["xdg-open", url])

    def _browse_payload(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select payload.bin",
            str(self._payload_path.parent if self._payload_path else _root_dir()),
            "Payload files (*.bin);;All files (*)",
        )
        if path:
            self._payload_path = Path(path)
            # Restart server so new provider picks up the chosen file location
            self._stop_server()
            self._start_server()
            self._refresh_payload_label()

    def _refresh_payload_label(self) -> None:
        # Explicit user selection wins; fall back to auto-detected root dir
        candidate = self._payload_path or (_root_dir() / "payload.bin")
        if candidate.exists():
            self._payload_warn.setText(f"payload.bin: {candidate.name} ✓")
            self._payload_warn.setStyleSheet(f"color:{GREEN}; font-size:12px; padding:4px;")
        else:
            self._payload_warn.setText(
                f"payload.bin not found — expected: {_root_dir()}"
            )
            self._payload_warn.setStyleSheet(
                f"color:{ORANGE}; font-size:12px; padding:4px;"
            )

    def closeEvent(self, event) -> None:
        self._stop_server()
        event.accept()


def run(host: str = "0.0.0.0", port: int = 8080) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("PSFree Lapse Loader")
    _apply_dark_palette(app)
    win = MainWindow(host=host, port=port)
    win.show()
    return app.exec()
