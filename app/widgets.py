"""清眸 ClearGaze 自定义控件（全部矢量绘制，可随 DPI / 分辨率缩放）。

约定：
  - 颜色、圆角、字号统一取自 theme.qcolor / theme.make_font；
  - 可交互控件全部支持键盘焦点可见（amber_deep / #F5C16C 焦点环）；
  - 自定义控件设置 accessibleName，便于无障碍工具识别。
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


def hex_of(color: str) -> str:
    return qcolor(color).name()


# ---------------------------------------------------------------------------
# 基础展示
# ---------------------------------------------------------------------------
class IconWidget(QWidget):
    """纯展示的矢量图标。"""

    def __init__(self, name: str, color: str = "ink_3", size: int = 20,
                 stroke: float = 1.7, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._name = name
        self._color = hex_of(color)
        self._stroke = stroke
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_icon(self, name: Optional[str] = None, color: Optional[str] = None) -> None:
        if name is not None:
            self._name = name
        if color is not None:
            self._color = hex_of(color)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        icons.draw_icon(painter, self._name, QRectF(0, 0, self.width(), self.height()),
                        self._color, self._stroke)


class IconChip(QWidget):
    """圆角底色 + 图标的色块。"""

    def __init__(self, name: str, fg: str, bg: str, size: int = 38, icon_size: int = 20,
                 radius: int = 12, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._name = name
        self._fg = hex_of(fg)
        self._bg = hex_of(bg)
        self._icon_size = icon_size
        self._radius = radius
        self.setFixedSize(size, size)

    def set_icon(self, name: str, fg: Optional[str] = None, bg: Optional[str] = None) -> None:
        self._name = name
        if fg:
            self._fg = hex_of(fg)
        if bg:
            self._bg = hex_of(bg)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self._bg))
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()),
                                self._radius, self._radius)
        pad = (self.width() - self._icon_size) / 2.0
        icons.draw_icon(painter, self._name,
                        QRectF(pad, pad, self._icon_size, self._icon_size),
                        self._fg, 1.8)


class BrandMark(QWidget):
    """品牌标志：松绿圆角方块 + 奶油眼眶 + 琥珀瞳仁。"""

    def __init__(self, size: int = 44, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        s = self.width() / 44.0
        painter.scale(s, s)
        gradient = QLinearGradient(0, 0, 44, 44)
        gradient.setColorAt(0.0, qcolor("#2A7563"))
        gradient.setColorAt(1.0, qcolor("#10372F"))
        painter.setPen(QPen(QColor(255, 255, 255, 34), 1.0))
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(0.5, 0.5, 43, 43), 13, 13)

        eye = QPainterPath()
        eye.moveTo(8.0, 22.6)
        eye.quadTo(22.0, 8.2, 36.0, 22.6)
        eye.quadTo(22.0, 35.6, 8.0, 22.6)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(qcolor("ink_inverse"), 2.5, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(eye)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(qcolor("amber"))
        painter.drawEllipse(QPointF(22.0, 22.2), 6.1, 6.1)
        painter.setBrush(qcolor("pine_deep"))
        painter.drawEllipse(QPointF(22.0, 22.2), 2.5, 2.5)
        painter.setBrush(qcolor("amber_soft"))
        painter.drawEllipse(QPointF(24.3, 20.0), 1.2, 1.2)


# ---------------------------------------------------------------------------
# 开关
# ---------------------------------------------------------------------------
class ToggleSwitch(QAbstractButton):
    """46×26 的胶囊开关；支持 Space / Enter 切换与可见焦点环。"""

    def __init__(self, checked: bool = False, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(bool(checked))
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def sizeHint(self) -> QSize:
        return QSize(46, 26)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        enabled = self.isEnabled()
        if self.isChecked():
            track = qcolor("pine") if enabled else qcolor("#A8BDB5")
        else:
            track = qcolor("#D6CFC2") if enabled else qcolor("#E6E0D6")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(QRectF(2, 2, 42, 22), 11, 11)

        knob_x = 24.0 if self.isChecked() else 4.0
        painter.setBrush(QColor(0, 0, 0, 22))
        painter.drawEllipse(QPointF(knob_x + 9, 14.5), 9.0, 9.0)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(knob_x + 9, 13.0), 9.0, 9.0)
        if self.isChecked():
            painter.setBrush(qcolor("pine"))
            painter.drawEllipse(QPointF(knob_x + 9, 13.0), 2.6, 2.6)

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(qcolor("amber_deep"), 2.0))
            painter.drawRoundedRect(QRectF(0.6, 0.6, 44.8, 24.8), 12.4, 12.4)
        if not enabled:
            painter.setBrush(QColor(244, 240, 232, 110))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(QRectF(0, 0, 46, 26), 12, 12)


# ---------------------------------------------------------------------------
# 渐变滑块
# ---------------------------------------------------------------------------
class GradientSlider(QSlider):
    """0–100 的渐变滑块（冷色 → 暖色）。键盘 ←/→ 可调，焦点环可见。"""

    COLORS = [(0.00, "#9DBCCB"), (0.40, "#F0C26B"), (0.78, "#E89A3E"), (1.00, "#D96B2C")]

    def __init__(self, value: int = 0, parent: Optional[QWidget] = None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setRange(0, 100)
        self.setSingleStep(1)
        self.setPageStep(5)
        self.setValue(int(value))
        self.setFixedHeight(36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("防蓝光强度百分比")

    def _pad(self) -> float:
        return 15.0

    def _value_from_x(self, x: float) -> int:
        usable = max(1.0, self.width() - 2 * self._pad())
        value = (x - self._pad()) / usable * 100.0
        return int(round(max(0.0, min(100.0, value))))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self.setValue(self._value_from_x(event.position().x()))
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self.isSliderDown():
            self.setValue(self._value_from_x(event.position().x()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.isSliderDown():
            self.setValue(self._value_from_x(event.position().x()))
            self.setSliderDown(False)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _color_at(self, ratio: float) -> QColor:
        ratio = max(0.0, min(1.0, ratio))
        stops = [(p, QColor(c)) for p, c in self.COLORS]
        for i in range(len(stops) - 1):
            p0, c0 = stops[i]
            p1, c1 = stops[i + 1]
            if p0 <= ratio <= p1:
                t = (ratio - p0) / max(1e-6, p1 - p0)
                return QColor(
                    int(c0.red() + (c1.red() - c0.red()) * t),
                    int(c0.green() + (c1.green() - c0.green()) * t),
                    int(c0.blue() + (c1.blue() - c0.blue()) * t),
                )
        return stops[-1][1]

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width, height = self.width(), self.height()
        cy = height / 2.0
        pad = self._pad()
        track_w = max(1.0, width - 2 * pad)
        track = QRectF(pad, cy - 5.0, track_w, 10.0)
        gradient = QLinearGradient(track.left(), 0, track.right(), 0)
        for pos, color in self.COLORS:
            gradient.setColorAt(pos, QColor(color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(track, 5, 5)

        if not self.isEnabled():
            painter.setBrush(QColor(255, 255, 255, 150))
            painter.drawRoundedRect(track, 5, 5)

        ratio = (self.value() - self.minimum()) / max(1, self.maximum() - self.minimum())
        x = pad + track_w * ratio

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(20, 35, 30, 30))
        painter.drawEllipse(QPointF(x, cy + 1.6), 13.6, 13.6)
        # 深色外描边：让拇指在白色卡片与渐变轨道上都保持 ≥ 3:1 的边界对比
        painter.setPen(QPen(QColor("#153F36"), 1.6))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QPointF(x, cy), 13.0, 13.0)
        ring = self._color_at(ratio) if self.isEnabled() else QColor("#B9C4BF")
        painter.setPen(QPen(ring, 3.0))
        painter.drawEllipse(QPointF(x, cy), 10.6, 10.6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#E8A23A") if self.value() > 0 and self.isEnabled()
                         else QColor("#B9C4BF"))
        painter.drawEllipse(QPointF(x, cy), 3.0, 3.0)

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(qcolor("amber_deep"), 2.0))
            painter.drawRoundedRect(QRectF(1, 1, width - 2, height - 2), 10, 10)


# ---------------------------------------------------------------------------
# 圆环进度
# ---------------------------------------------------------------------------
class RingProgress(QWidget):
    """深色背景上的进度环（hero / 休息引导通用）。"""

    def __init__(self, diameter: int = 136, thickness: float = 10.0, value: float = 1.0,
                 title: str = "", sub: str = "", variant: str = "hero",
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._d = diameter
        self._t = thickness
        self._value = max(0.0, min(1.0, value))
        self._title = title
        self._sub = sub
        self._variant = variant
        self.setFixedSize(diameter, diameter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_value(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._value) > 1e-4:
            self._value = value
            self.update()

    def set_text(self, title: str, sub: str = "") -> None:
        self._title, self._sub = title, sub
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        d = float(self._d)
        inset = self._t / 2.0 + 2.0
        rect = QRectF(inset, inset, d - 2 * inset, d - 2 * inset)

        if self._variant == "hero":
            track_color = QColor(247, 242, 231, 30)
            c1, c2, title_color, sub_color = qcolor("#F5C16C"), qcolor("#F7F2E7"), qcolor("ink_inverse"), qcolor("hero_dim")
        else:
            track_color = QColor(247, 242, 231, 34)
            c1, c2, title_color, sub_color = qcolor("#F5C16C"), qcolor("#E8A23A"), qcolor("ink_inverse"), qcolor("hero_dim")

        track_pen = QPen(track_color, self._t, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(rect, 0, 360 * 16)

        if self._value > 0.001:
            gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
            gradient.setColorAt(0.0, c1)
            gradient.setColorAt(1.0, c2)
            pen = QPen(QBrush(gradient), self._t, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            span = int(-360 * 16 * self._value)
            painter.drawArc(rect, 90 * 16, span)

        title_font = make_font(max(22, int(d * 0.235)), 700, numeric=True)
        painter.setFont(title_font)
        painter.setPen(title_color)
        has_sub = bool(self._sub)
        title_rect = QRectF(0, d * 0.27 if has_sub else d * 0.33, d,
                            d * 0.36)
        painter.drawText(title_rect, ALIGN_CENTER, self._title)
        if has_sub:
            painter.setFont(make_font(max(10, int(d * 0.082)), 500))
            painter.setPen(sub_color)
            painter.drawText(QRectF(0, d * 0.585, d, d * 0.18), ALIGN_CENTER, self._sub)


# ---------------------------------------------------------------------------
# 侧栏导航按钮
# ---------------------------------------------------------------------------
class NavButton(QAbstractButton):
    def __init__(self, icon_name: str, text: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._icon_name = icon_name
        self._hover = False
        self.setText(text)
        self.setCheckable(True)
        self.setFixedHeight(46)
        self.setSizePolicy(QSP.Policy.Expanding, QSP.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(text)

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        active = self.isChecked()
        if active:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(qcolor("nav_active"))
            painter.drawRoundedRect(rect, 13, 13)
            icon_color = qcolor("pine").name()
            text_color = qcolor("pine")
            font = make_font(14, 700)
        else:
            if self._hover:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(247, 242, 231, 20))
                painter.drawRoundedRect(rect, 13, 13)
            icon_color = qcolor("nav_text").name()
            text_color = qcolor("nav_text")
            font = make_font(14, 500)

        icons.draw_icon(painter, self._icon_name, QRectF(16, (h - 20) / 2.0, 20, 20),
                        icon_color, 1.8)
        painter.setFont(font)
        painter.setPen(text_color)
        painter.drawText(QRectF(48, 0, w - 70, h), ALIGN_LEFT_VCENTER, self.text())
        if active:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(qcolor("amber"))
            painter.drawEllipse(QPointF(w - 18, h / 2.0), 3.2, 3.2)

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            ring = qcolor("pine_deep") if active else qcolor("#F5C16C")
            painter.setPen(QPen(ring, 2.0))
            painter.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 12.5, 12.5)



# ---------------------------------------------------------------------------
# 兼容导出：其余控件在 widgets_extra.py（仅为控制单文件体积而拆分）
# ---------------------------------------------------------------------------
from .widgets_extra import (  # noqa: E402,F401
    Banner, FilterPreview, SlimProgress, StatCard, Stepper, Toast, WeeklyChart,
    add_shadow, clear_layout, config_fmt_minutes, make_button, make_card, make_divider,
    make_icon_button, make_label, repolish,
)
