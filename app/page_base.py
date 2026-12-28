"""清眸 ClearGaze 五个页面：总览 / 护眼模式 / 休息计划 / 数据与节律 / 护眼科普。"""

from __future__ import annotations

import copy
import math
from datetime import date, datetime
from typing import List, Optional, Sequence, Tuple

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import config
from . import engine
from . import icons
from .engine import equiv_kelvin
from .theme import make_font, qcolor
from .widgets import (
    ALIGN_CENTER,
    ALIGN_LEFT_VCENTER,
    ALIGN_RIGHT_VCENTER,
    Banner,
    FilterPreview,
    GradientSlider,
    IconChip,
    IconWidget,
    RingProgress,
    SlimProgress,
    StatCard,
    Stepper,
    ToggleSwitch,
    WeeklyChart,
    add_shadow,
    clear_layout,
    config_fmt_minutes,
    hex_of,
    make_button,
    make_card,
    make_divider,
    make_icon_button,
    make_label,
    repolish,
)


# ---------------------------------------------------------------------------
# 页面基类与公共构件
# ---------------------------------------------------------------------------
class Page(QWidget):
    """放在 QScrollArea 中、最大宽度 1440 居中、高度不足时纵向滚动。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self.scroll.viewport().setAutoFillBackground(False)
        self.content = QWidget()
        self.content.setMaximumWidth(1520)
        self.content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding)
        self.body = QVBoxLayout(self.content)
        self.body.setContentsMargins(28, 4, 28, 22)
        self.body.setSpacing(14)
        self.scroll.setWidget(self.content)
        outer.addWidget(self.scroll)


def page_header(title: str, subtitle: str):
    row = QHBoxLayout()
    row.setSpacing(12)
    col = QVBoxLayout()
    col.setSpacing(2)
    title_label = make_label(title, obj="h1")
    sub_label = make_label(subtitle, obj="sub")
    col.addWidget(title_label)
    col.addWidget(sub_label)
    row.addLayout(col)
    row.addStretch(1)
    return row, title_label, sub_label


def _dot(color: str, size: int = 6) -> QLabel:
    lbl = QLabel()
    lbl.setFixedSize(size, size)
    lbl.setStyleSheet(f"background: {hex_of(color)}; border-radius: {size // 2}px;")
    return lbl


# ---------------------------------------------------------------------------
# 总览：Hero / 护眼卡 / 节律卡 / 贴士卡
# ---------------------------------------------------------------------------
