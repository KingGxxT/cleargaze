"""清眸 ClearGaze 自定义控件（续）：按钮工厂、Banner、StatCard、Stepper、FilterPreview、图表与 Toast。

由 app/widgets.py（基础控件）拆分；对外请继续 `from .widgets import ...`。
"""

from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence

from PySide6.QtCore import (
    QEvent,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy as QSP,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from . import icons
from .theme import make_font, qcolor

ALIGN_LEFT_VCENTER = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ALIGN_CENTER = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
ALIGN_RIGHT_VCENTER = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

from .widgets import IconChip, IconWidget, hex_of  # noqa: F401


# ---------------------------------------------------------------------------
# 按钮工厂 / 通用小工具
# ---------------------------------------------------------------------------
_ICON_COLOR_BY_VARIANT = {
    "primary": "ink_inverse", "amber": "ink", "ghost": "ink_2", "soft": "pine",
    "darkGhost": "ink_inverse", "linkBtn": "pine", "linkDark": "#F5C16C",
    "step": "ink_2", "chip": "ink_2", "chipCream": "hero_dim",
    "icon": "ink_2", "win": "ink_2",
}


def make_button(text: str = "", variant: str = "ghost", icon_name: Optional[str] = None,
                icon_color: Optional[str] = None, height: int = 38, width: Optional[int] = None,
                parent: Optional[QWidget] = None) -> QPushButton:
    button = QPushButton(text, parent)
    button.setProperty("variant", variant)
    button.setFixedHeight(height)
    if width:
        button.setFixedWidth(width)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    if icon_name:
        color = icon_color or _ICON_COLOR_BY_VARIANT.get(variant, "ink_2")
        button.setIcon(icons.make_icon(icon_name, hex_of(color), 16, 1.8))
        button.setIconSize(QSize(16, 16))
    return button


def make_icon_button(icon_name: str, tooltip: str, color: str = "ink_2", size: int = 34,
                     icon_size: int = 18, variant: str = "icon",
                     parent: Optional[QWidget] = None) -> QPushButton:
    button = QPushButton(parent)
    button.setProperty("variant", variant)
    button.setFixedSize(size, size)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    button.setIcon(icons.make_icon(icon_name, hex_of(color), icon_size, 1.8))
    button.setIconSize(QSize(icon_size, icon_size))
    button.setToolTip(tooltip)
    button.setAccessibleName(tooltip)
    return button


def make_card(variant: str = "card", margins=(20, 18, 20, 18), spacing: int = 12) -> QFrame:
    frame = QFrame()
    frame.setObjectName(variant)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return frame


def add_shadow(widget: QWidget, blur: int = 36, dy: int = 10, alpha: int = 46) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    effect.setColor(QColor(20, 35, 30, alpha))
    widget.setGraphicsEffect(effect)


def make_divider() -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    line.setFixedHeight(1)
    return line


def make_label(text: str = "", obj: Optional[str] = None, size: Optional[int] = None,
               weight: int = 400, color: Optional[str] = None, numeric: bool = False,
               wrap: bool = False, align=None) -> QLabel:
    label = QLabel(text)
    if obj:
        label.setObjectName(obj)
    if size:
        label.setFont(make_font(size, weight, numeric))
    if color:
        label.setStyleSheet(f"color: {hex_of(color)};")
    label.setWordWrap(wrap)
    if align is not None:
        label.setAlignment(align)
    return label


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def repolish(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


# ---------------------------------------------------------------------------
# 提示条
# ---------------------------------------------------------------------------
class Banner(QFrame):
    dismissed = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._kind = "info"
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 8, 9)
        layout.setSpacing(10)
        self.icon = IconWidget("info", "amber_deep", 18)
        self.text_label = make_label("", obj="caption", wrap=True)
        self.close_button = make_icon_button("close", "关闭提示", "ink_2", 26, 14)
        layout.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.text_label, 1)
        layout.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        self.close_button.clicked.connect(self.dismiss)
        self.setVisible(False)
        self.set_kind("info")

    def set_kind(self, kind: str) -> None:
        self._kind = kind
        self.setObjectName("bannerError" if kind == "error" else "banner")
        color = "coral_deep" if kind == "error" else "amber_deep"
        text_color = hex_of("coral_deep") if kind == "error" else "#6F4507"
        self.icon.set_icon("info", color)
        self.close_button.setIcon(icons.make_icon("close", hex_of(color), 14, 1.8))
        self.text_label.setStyleSheet(f"color: {text_color}; font-size: 12px;")
        repolish(self)

    def show_message(self, text: str, kind: str = "info") -> None:
        if kind != self._kind:
            self.set_kind(kind)
        self.text_label.setText(text)
        self.setVisible(True)

    def dismiss(self) -> None:
        self.setVisible(False)
        self.dismissed.emit()


# ---------------------------------------------------------------------------
# 统计卡
# ---------------------------------------------------------------------------
class StatCard(QFrame):
    def __init__(self, icon_name: str, icon_fg: str, icon_bg: str, label: str,
                 value: str = "0", caption: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setMinimumHeight(122)
        self.setSizePolicy(QSP.Policy.Expanding, QSP.Policy.Preferred)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(0)

        top = QHBoxLayout()
        top.setSpacing(0)
        self.chip = IconChip(icon_name, icon_fg, icon_bg, 32, 17, 10)
        top.addWidget(self.chip)
        top.addStretch(1)
        root.addLayout(top)
        root.addSpacing(8)

        self._label = make_label(label, obj="caption")
        root.addWidget(self._label)
        self.value_label = make_label(value, size=24, weight=700, numeric=True, color="ink")
        root.addWidget(self.value_label)
        self.caption_label = make_label(caption, obj="micro")
        root.addWidget(self.caption_label)

    def set_value(self, value: str, caption: Optional[str] = None) -> None:
        self.value_label.setText(value)
        if caption is not None:
            self.caption_label.setText(caption)


# ---------------------------------------------------------------------------
# 步进器
# ---------------------------------------------------------------------------
class Stepper(QWidget):
    valueChanged = Signal(int)

    def __init__(self, value: int, minimum: int, maximum: int, step: int,
                 formatter: Callable[[int], str], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._min, self._max, self._step = int(minimum), int(maximum), max(1, int(step))
        self._fmt = formatter
        self._value = max(self._min, min(self._max, int(value)))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.btn_minus = make_icon_button("minus", "减少", "ink_2", 30, 15, "step")
        self.btn_plus = make_icon_button("plus", "增加", "ink_2", 30, 15, "step")
        self.label = make_label(self._fmt(self._value), size=14, weight=700, color="ink",
                                align=ALIGN_CENTER)
        self.label.setMinimumWidth(92)
        layout.addWidget(self.btn_minus)
        layout.addWidget(self.label)
        layout.addWidget(self.btn_plus)
        self.btn_minus.clicked.connect(lambda: self._nudge(-self._step))
        self.btn_plus.clicked.connect(lambda: self._nudge(self._step))
        self._refresh_limits()

    def value(self) -> int:
        return self._value

    def set_value(self, value: int, emit: bool = False) -> None:
        value = max(self._min, min(self._max, int(value)))
        changed = value != self._value
        self._value = value
        self.label.setText(self._fmt(value))
        self._refresh_limits()
        if changed and emit:
            self.valueChanged.emit(value)

    def _nudge(self, delta: int) -> None:
        self.set_value(self._value + delta, emit=True)

    def _refresh_limits(self) -> None:
        self.btn_minus.setEnabled(self._value > self._min)
        self.btn_plus.setEnabled(self._value < self._max)


# ---------------------------------------------------------------------------
# 护眼模式对比预览
# ---------------------------------------------------------------------------
def _overlay_alpha_local(percent: float) -> float:
    return 0.40 * max(0.0, min(100.0, float(percent))) / 100.0


class FilterPreview(QWidget):
    """两张并排的模拟屏幕：原始屏幕 vs 护眼模式。"""

    def __init__(self, percent: int = 35, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._percent = max(0, min(100, int(percent)))
        self.setFixedHeight(158)
        self.setSizePolicy(QSP.Policy.Expanding, QSP.Policy.Fixed)
        self.setAccessibleName("护眼模式前后对比预览")

    def set_percent(self, percent: int) -> None:
        percent = max(0, min(100, int(percent)))
        if percent != self._percent:
            self._percent = percent
            self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        gap = 14.0
        panel_w = max(10.0, (w - gap) / 2.0)
        self._paint_panel(painter, QRectF(0, 0, panel_w, h), False)
        self._paint_panel(painter, QRectF(panel_w + gap, 0, panel_w, h), True)

    def _paint_panel(self, painter: QPainter, rect: QRectF, filtered: bool) -> None:
        w, h = rect.width(), rect.height()
        path = QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        painter.save()
        painter.setClipPath(path)

        bg = QLinearGradient(rect.topLeft(), rect.bottomRight())
        bg.setColorAt(0.0, QColor("#D9E8EE"))
        bg.setColorAt(1.0, QColor("#F5EBDC"))
        painter.fillRect(rect, bg)

        # 窗外太阳
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(245, 198, 112, 225))
        painter.drawEllipse(QPointF(rect.right() - w * 0.16, rect.top() + h * 0.27),
                            min(24.0, h * 0.18), min(24.0, h * 0.18))

        # 浏览器窗口
        wx, wy = rect.x() + 14, rect.y() + 14
        ww, wh = w - 28, h - 28
        painter.setBrush(QColor(255, 255, 255, 238))
        painter.drawRoundedRect(QRectF(wx, wy, ww, wh), 12, 12)
        for k in range(3):
            painter.setBrush(QColor("#E8A23A") if k == 0 else QColor(202, 212, 208))
            painter.drawEllipse(QPointF(wx + 15 + k * 9, wy + 13), 2.4, 2.4)

        # 左侧栏
        painter.setBrush(QColor("#E3EFEA"))
        painter.drawRoundedRect(QRectF(wx + 11, wy + 25, ww * 0.19, wh - 37), 6, 6)

        # 文本行
        line_x = wx + ww * 0.26
        line_w = ww * 0.35
        painter.setBrush(QColor("#28574C"))
        painter.drawRoundedRect(QRectF(line_x, wy + 29, line_w * 0.62, 7), 3.5, 3.5)
        for j, frac in enumerate((0.95, 0.76, 0.88)):
            painter.setBrush(QColor(170, 184, 177, 180))
            painter.drawRoundedRect(QRectF(line_x, wy + 45 + j * 11, line_w * frac, 5), 2.5, 2.5)
        painter.setBrush(QColor("#E8A23A"))
        painter.drawRoundedRect(QRectF(line_x, wy + 45 + 3 * 11 + 4, line_w * 0.42, 12), 6, 6)

        # 配图
        photo = QRectF(wx + ww * 0.65, wy + 25, ww * 0.28, wh - 37)
        pg = QLinearGradient(photo.topLeft(), photo.bottomRight())
        pg.setColorAt(0.0, QColor("#BCE0E6"))
        pg.setColorAt(1.0, QColor("#F4D9A6"))
        painter.setBrush(pg)
        painter.drawRoundedRect(photo, 7, 7)
        hill = QPolygonF([
            photo.bottomLeft(),
            QPointF(photo.left() + photo.width() * 0.34, photo.top() + photo.height() * 0.56),
            QPointF(photo.left() + photo.width() * 0.64, photo.top() + photo.height() * 0.74),
            QPointF(photo.right(), photo.top() + photo.height() * 0.62),
            photo.bottomRight(),
        ])
        painter.setBrush(QColor("#2F6E5E"))
        painter.drawPolygon(hill)

        if filtered:
            alpha = int(round(255 * _overlay_alpha_local(self._percent)))
            if alpha > 0:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(255, 141, 47, alpha))
                painter.drawRect(rect)
        painter.restore()

        # 边框
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(30, 42, 38, 30), 1.0))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 15.5, 15.5)

        # 标签
        text = f"护眼模式 · {self._percent}%" if filtered else "原始屏幕"
        font = make_font(11, 700)
        fm = QFontMetrics(font)
        pill = QRectF(rect.x() + 12, rect.bottom() - 12 - 24,
                      fm.horizontalAdvance(text) + 22, 24)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 238))
        painter.drawRoundedRect(pill, 12, 12)
        painter.setFont(font)
        painter.setPen(QColor("#1E2A26"))
        painter.drawText(pill, ALIGN_CENTER, text)


# ---------------------------------------------------------------------------
# 细进度条
# ---------------------------------------------------------------------------
class SlimProgress(QWidget):
    def __init__(self, value: float = 0.0, color: str = "pine", height: int = 8,
                 track: str = "#EDE7DC", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._value = max(0.0, min(1.0, float(value)))
        self._color = color
        self._track = track
        self._h = height
        self.setFixedHeight(height)
        self.setSizePolicy(QSP.Policy.Expanding, QSP.Policy.Fixed)

    def set_value(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._value) > 1e-4:
            self._value = value
            self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._track))
        painter.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        if self._value > 0:
            fill_w = max(h, w * self._value)
            painter.setBrush(qcolor(self._color))
            painter.drawRoundedRect(QRectF(0, 0, fill_w, h), h / 2, h / 2)


# ---------------------------------------------------------------------------
# 近 7 日用眼柱状图
# ---------------------------------------------------------------------------
class WeeklyChart(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._data: List[dict] = []
        self.setMinimumHeight(186)
        self.setSizePolicy(QSP.Policy.Expanding, QSP.Policy.Expanding)
        self.setAccessibleName("近 7 日用眼时长柱状图")

    def set_data(self, series: Sequence[dict]) -> None:
        self._data = list(series)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if not self._data:
            return
        w, h = float(self.width()), float(self.height())
        left, right, top, bottom = 38.0, 8.0, 24.0, 28.0
        plot = QRectF(left, top, max(10.0, w - left - right), max(10.0, h - top - bottom))

        minutes = [max(0.0, d.get("active_sec", 0) / 60.0) for d in self._data]
        raw_max = max(minutes + [60.0])
        nice_max = 60.0 * math.ceil(raw_max / 60.0)
        if nice_max < 60:
            nice_max = 60.0
        ticks = [0.0, nice_max / 2.0, nice_max]

        grid_pen = QPen(QColor("#ECE6DC"), 1.0)
        label_font = make_font(11, 500)
        for tick in ticks:
            y = plot.bottom() - plot.height() * (tick / nice_max)
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setFont(label_font)
            painter.setPen(qcolor("ink_3"))
            text = f"{tick / 60:.1f}h".replace(".0h", "h") if tick > 0 else "0"
            painter.drawText(QRectF(0, y - 9, left - 8, 18), ALIGN_RIGHT_VCENTER, text)

        n = len(self._data)
        slot = plot.width() / max(1, n)
        bar_w = min(34.0, max(12.0, slot * 0.40))
        for i, item in enumerate(self._data):
            cx = plot.left() + slot * (i + 0.5)
            minutes_i = minutes[i]
            bar_h = plot.height() * min(1.0, minutes_i / nice_max) if nice_max > 0 else 0.0
            bar_h = max(bar_h, 3.0) if minutes_i > 0 else 3.0
            bar = QRectF(cx - bar_w / 2.0, plot.bottom() - bar_h, bar_w, bar_h)
            gradient = QLinearGradient(bar.topLeft(), bar.bottomLeft())
            if item.get("is_today"):
                gradient.setColorAt(0.0, QColor("#C98420"))
                gradient.setColorAt(1.0, QColor("#A9650F"))
            else:
                gradient.setColorAt(0.0, QColor("#5E9788"))
                gradient.setColorAt(1.0, QColor("#2C6C5D"))
            if minutes_i <= 0:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#E4DED3"))
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(gradient)
            painter.drawRoundedRect(bar, min(8.0, bar_w / 2.0), min(8.0, bar_w / 2.0))

            # 今日柱顶数值
            if item.get("is_today") and minutes_i > 0:
                painter.setFont(make_font(11, 700, numeric=True))
                painter.setPen(qcolor("ink"))
                painter.drawText(QRectF(cx - 40, bar.top() - 22, 80, 18),
                                 Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                                 f"{config_fmt_minutes(minutes_i)}")

            # X 轴标签
            is_today = bool(item.get("is_today"))
            painter.setFont(make_font(11, 700 if is_today else 500))
            painter.setPen(qcolor("pine") if is_today else qcolor("ink_3"))
            painter.drawText(QRectF(cx - slot / 2.0, plot.bottom() + 6, slot, 18),
                             Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                             str(item.get("label", "")))


def config_fmt_minutes(minutes: float) -> str:
    total = int(round(minutes))
    h, m = divmod(total, 60)
    if h and m:
        return f"{h}h{m:02d}m"
    if h:
        return f"{h}h"
    return f"{m}m"


# ---------------------------------------------------------------------------
# Toast（浮在窗口底部的轻提示）
# ---------------------------------------------------------------------------
class Toast(QLabel):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            "background: #153F36; color: #F7F2E7; border-radius: 14px; "
            "padding: 10px 18px; font-size: 12px; font-weight: 600;"
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str, duration_ms: int = 2600) -> None:
        self.setText(text)
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None:
            x = int((parent.width() - self.width()) / 2)
            y = int(parent.height() - self.height() - 34)
            self.move(max(0, x), max(0, y))
        self.show()
        self.raise_()
        self._timer.start(duration_ms)
