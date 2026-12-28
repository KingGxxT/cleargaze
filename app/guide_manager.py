"""休息引导控制器 GuideManager（由 app/overlay.py 拆分）。"""

from __future__ import annotations

import math
import random
import sys
import time
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFontMetrics,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QScreen,
)
from PySide6.QtWidgets import QPushButton, QWidget

from . import icons
from .config import (
    KIND_LABELS,
    PALETTE,
    SNOOZE_SEC,
    fmt_clock,
)
from .engine import overlay_rgba
from .theme import make_font, qcolor

from .guide_window import GuideWindow, _GUIDE_CONTENT  # noqa: F401


class GuideManager(QObject):
    """休息引导控制器。start() 后每 200ms 刷新剩余时间；结束发出 closed 信号。"""

    closed = Signal(str, str, float, bool)  # kind, outcome(done/skip/snooze), actual_sec, preview
    opened = Signal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._windows: List[GuideWindow] = []
        self._state: Dict[str, Any] = {}
        self._active = False
        self._started_mono = 0.0
        self._last_remaining = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._tick)
        self._primary: Optional[GuideWindow] = None
        self._closing = False

    @property
    def active(self) -> bool:
        return self._active

    @property
    def current_kind(self) -> Optional[str]:
        return self._state.get("kind") if self._active else None

    def start(self, kind: str, duration_sec: float, *, preview: bool = False,
              reduce_motion: bool = False, title: Optional[str] = None) -> bool:
        if self._active or kind not in _GUIDE_CONTENT:
            return False
        duration = max(1.0, float(duration_sec))
        content = _GUIDE_CONTENT[kind]
        self._state = {
            "kind": kind,
            "title": title or content["title"],
            "subtitle": content["subtitle"],
            "kicker": content["kicker"],
            "chips": list(content["chips"]),
            "hint": content["hint"],
            "duration": duration,
            "remaining": duration,
            "phase": 0.0,
            "reduce_motion": bool(reduce_motion),
            "preview": bool(preview),
            "done_enabled": False,
        }
        self._active = True
        self._closing = False
        self._started_mono = time.monotonic()
        self._last_remaining = duration

        primary_screen = QGuiApplication.primaryScreen()
        screens = QGuiApplication.screens()
        ordered = [primary_screen] + [s for s in screens if s is not primary_screen]
        self._windows = []
        self._primary = None
        for screen in ordered:
            if screen is None:
                continue
            interactive = screen is primary_screen
            win = GuideWindow(screen, interactive=interactive)
            win.sync_state(self._state)
            if interactive:
                win.on_done = lambda: self._finish("done")
                win.on_snooze = lambda: self._finish("snooze")
                win.on_skip = lambda: self._finish("skip")
                self._primary = win
            self._windows.append(win)
            win.show()
            if interactive:
                win.raise_()
                win.activateWindow()
                win.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
            else:
                win.show()

        self._timer.start()
        self.opened.emit(kind)
        return True

    def _tick(self) -> None:
        if not self._active:
            return
        elapsed = time.monotonic() - self._started_mono
        remaining = max(0.0, float(self._state["duration"]) - elapsed)
        self._state["remaining"] = remaining
        self._state["phase"] = elapsed
        self._state["done_enabled"] = elapsed >= 3.0
        for win in self._windows:
            win.sync_state(self._state)
        self._last_remaining = remaining
        if remaining <= 0.001:
            self._finish("done")

    def _finish(self, outcome: str) -> None:
        if not self._active or self._closing:
            return
        self._closing = True
        self._timer.stop()
        elapsed = max(0.0, time.monotonic() - self._started_mono)
        # 用计时值计算实际时长，避免剩余时间向下取整的误差
        actual = min(float(self._state["duration"]), elapsed)
        kind = str(self._state["kind"])
        preview = bool(self._state.get("preview", False))
        self._active = False
        for win in self._windows:
            win.hide()
            win.close()
            win.deleteLater()
        self._windows = []
        self._primary = None
        self._closing = False
        # 延迟发出信号，避免在按钮点击回调中销毁窗口自身导致崩溃
        QTimer.singleShot(0, lambda: self.closed.emit(kind, outcome, actual, preview))

    def abort(self) -> None:
        """退出程序时强制关闭引导，不发信号、不计统计。"""
        self._timer.stop()
        self._active = False
        self._closing = True
        for win in self._windows:
            try:
                win.hide()
                win.close()
                win.deleteLater()
            except Exception:
                pass
        self._windows = []
        self._primary = None
        self._closing = False
