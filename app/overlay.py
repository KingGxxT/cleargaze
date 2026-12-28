"""全屏层：护眼模式遮罩 + 休息引导（远眺 / 休息 / 起身活动）。

设计要点：
  - 遮罩与引导按 QScreen.geometry()（逻辑坐标）逐屏创建，全部 QPainter 矢量绘制；
  - 遮罩使用 Win32 扩展样式 WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
    实现点击穿透、不抢焦点、不进任务栏；
  - 休息引导由 GuideManager 统一计时（单调时钟），每屏一个窗口，仅主屏按钮可交互。
"""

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

# ---------------------------------------------------------------------------
# Win32 helpers
# ---------------------------------------------------------------------------
_GWL_EXSTYLE = -20
_WS_EX_LAYERED = 0x00080000
_WS_EX_TRANSPARENT = 0x00000020
_WS_EX_TOOLWINDOW = 0x00000080
_WS_EX_NOACTIVATE = 0x08000000


def set_win_exstyle(widget: QWidget, *, click_through: bool, no_activate: bool,
                    tool_window: bool = True) -> int:
    """给顶层窗口追加 Win32 扩展样式并返回最终值（非 Windows 返回 0）。"""
    if sys.platform != "win32":
        return 0
    try:
        import ctypes

        user32 = ctypes.windll.user32
        hwnd = int(widget.winId())
        ex = int(user32.GetWindowLongW(hwnd, _GWL_EXSTYLE))
        if click_through:
            ex |= _WS_EX_LAYERED | _WS_EX_TRANSPARENT
        if no_activate:
            ex |= _WS_EX_NOACTIVATE
        if tool_window:
            ex |= _WS_EX_TOOLWINDOW
        user32.SetWindowLongW(hwnd, _GWL_EXSTYLE, ex)
        return ex
    except Exception:
        return 0


# ---------------------------------------------------------------------------
# 防蓝光遮罩
# ---------------------------------------------------------------------------
class BlueOverlayWindow(QWidget):
    def __init__(self, screen: QScreen, percent: int = 0):
        super().__init__(None)
        self._screen = screen
        self._percent = 0
        self._ex_style = 0
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setGeometry(screen.geometry())
        self.set_percent(percent)

    @property
    def ex_style(self) -> int:
        return self._ex_style

    @property
    def percent(self) -> int:
        return self._percent

    def set_percent(self, percent: int) -> None:
        percent = max(0, min(100, int(percent)))
        self._percent = percent
        self.setAccessibleName(f"防蓝光遮罩 {percent}%")
        self.update()

    def show_overlay(self) -> None:
        self.setGeometry(self._screen.geometry())
        self.show()
        self._ex_style = set_win_exstyle(self, click_through=True, no_activate=True)
        self.repaint()

    def paintEvent(self, _event) -> None:
        if self._percent <= 0:
            return
        rgba = overlay_rgba(self._percent)
        if rgba[3] <= 0:
            return
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(*rgba))


class BlueLightManager(QObject):
    """管理每块屏幕的防蓝光遮罩：apply() 按当前设置显示/隐藏/更新。"""

    def __init__(self, settings: dict, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.settings = settings
        self._overlays: Dict[str, BlueOverlayWindow] = {}
        self._suspended = False
        self._last_error: Optional[str] = None
        app = QGuiApplication.instance()
        if app is not None:
            app.screenAdded.connect(self._on_screens_changed)
            app.screenRemoved.connect(self._on_screens_changed)
            app.primaryScreenChanged.connect(self._on_screens_changed)
        for screen in QGuiApplication.screens():
            self._watch(screen)

    def _watch(self, screen: QScreen) -> None:
        try:
            screen.geometryChanged.connect(self._on_geometry_changed)
        except Exception:
            pass

    def _on_geometry_changed(self, *_args) -> None:
        self.apply()

    def _on_screens_changed(self, *_args) -> None:
        for screen in QGuiApplication.screens():
            self._watch(screen)
            key = self._key(screen)
            if key not in self._overlays:
                self._overlays[key] = BlueOverlayWindow(screen, 0)
        existing = {self._key(s) for s in QGuiApplication.screens()}
        for key in list(self._overlays.keys()):
            if key not in existing:
                win = self._overlays.pop(key)
                win.close()
                win.deleteLater()
        self.apply()

    @staticmethod
    def _key(screen: QScreen) -> str:
        return screen.name() or str(id(screen))

    @property
    def last_error(self) -> Optional[str]:
        return self._last_error

    def set_suspended(self, suspended: bool) -> None:
        """休息引导打开时暂停遮罩（引导关闭后恢复）。"""
        self._suspended = bool(suspended)
        self.apply()

    def effective_percent(self) -> int:
        if not self.settings.get("blue_enabled"):
            return 0
        return int(self.settings.get("blue_percent", 0))

    def apply(self) -> None:
        try:
            percent = self.effective_percent()
            show = percent > 0 and not self._suspended
            screens = QGuiApplication.screens()
            for screen in screens:
                key = self._key(screen)
                win = self._overlays.get(key)
                if win is None:
                    win = BlueOverlayWindow(screen, percent)
                    self._watch(screen)
                    self._overlays[key] = win
                win.set_percent(percent)
                if show:
                    if not win.isVisible():
                        win.show_overlay()
                    else:
                        if win.geometry() != screen.geometry():
                            win.setGeometry(screen.geometry())
                        win.raise_()
                elif win.isVisible():
                    win.hide()
            self._last_error = None
        except Exception as exc:  # 遮罩失败不应让程序崩溃
            self._last_error = f"{type(exc).__name__}: {exc}"
            for win in self._overlays.values():
                try:
                    win.hide()
                except Exception:
                    pass

    @property
    def active_count(self) -> int:
        return sum(1 for w in self._overlays.values() if w.isVisible())

    def overlay_for(self, screen: QScreen) -> Optional[BlueOverlayWindow]:
        return self._overlays.get(self._key(screen))

    def shutdown(self) -> None:
        """退出程序前关闭所有遮罩窗口。"""
        for win in self._overlays.values():
            try:
                win.hide()
                win.close()
            except Exception:
                pass
        self._overlays.clear()



# ---------------------------------------------------------------------------
# 兼容导出：休息引导实现见 guide_window.py / guide_manager.py
# ---------------------------------------------------------------------------
from .guide_manager import GuideManager  # noqa: E402,F401
