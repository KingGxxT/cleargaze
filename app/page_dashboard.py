"""清眸页面：总览 Dashboard（由 app/pages.py 拆分；共享基类见 page_base.py）。"""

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

from .page_base import Page, _dot, page_header  # noqa: F401


class HeroCard(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setMinimumHeight(238)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root = QHBoxLayout(self)
        root.setContentsMargins(26, 20, 24, 20)
        root.setSpacing(10)

        left = QVBoxLayout()
        left.setSpacing(0)
        kick_row = QHBoxLayout()
        kick_row.setSpacing(8)
        kick_row.addWidget(_dot("#F5C16C", 8), 0, Qt.AlignmentFlag.AlignVCenter)
        self.kicker = make_label("下一项 · 远眺", obj="heroKicker")
        kick_row.addWidget(self.kicker)
        kick_row.addStretch(1)
        left.addLayout(kick_row)
        left.addSpacing(6)
        self.count = make_label("--:--", obj="heroCount")
        left.addWidget(self.count)
        self.sub = make_label("", obj="heroSub")
        left.addWidget(self.sub)
        left.addStretch(1)
        left.addSpacing(6)
        self.plan_row = QHBoxLayout()
        self.plan_row.setSpacing(14)
        self.plan_labels: List[QLabel] = []
        for _ in range(3):
            lbl = make_label("", obj="heroSmall")
            self.plan_labels.append(lbl)
            self.plan_row.addWidget(lbl)
        self.plan_row.addStretch(1)
        left.addLayout(self.plan_row)
        root.addLayout(left, 1)

        self.ring = RingProgress(150, 11, 1.0, "20", "分钟", "hero")
        root.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignVCenter)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 22, 22)
        grad = QLinearGradient(0, 0, w, h)
        grad.setColorAt(0.0, QColor("#0F362E"))
        grad.setColorAt(0.55, QColor("#1B5346"))
        grad.setColorAt(1.0, QColor("#266656"))
        painter.fillPath(path, QBrush(grad))

        painter.save()
        painter.setClipPath(path)
        cx, cy = w - 102.0, h / 2.0
        glow = QRadialGradient(QPointF(cx, cy), 220.0)
        glow.setColorAt(0.0, QColor(245, 193, 108, 66))
        glow.setColorAt(0.48, QColor(245, 193, 108, 20))
        glow.setColorAt(1.0, QColor(245, 193, 108, 0))
        painter.fillRect(QRectF(0, 0, w, h), glow)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for radius, alpha in ((116, 18), (154, 13), (194, 10)):
            painter.setPen(QPen(QColor(247, 242, 231, alpha), 1.2))
            painter.drawEllipse(QPointF(cx, cy), float(radius), float(radius))
        # 左下角大弧线，增加层次
        painter.setPen(QPen(QColor(247, 242, 231, 14), 1.0))
        painter.drawArc(QRectF(-w * 0.28, h * 0.38, w * 0.92, h * 1.15), 10 * 16, 72 * 16)
        # 顶部细高光
        painter.setPen(QPen(QColor(255, 255, 255, 20), 1.0))
        painter.drawLine(QPointF(26, 1.5), QPointF(w - 26, 1.5))
        painter.restore()

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 28), 1.0))
        painter.drawPath(path)

    def set_state(self, kicker: str, count: str, sub: str, ring_value: float,
                  ring_title: str, ring_sub: str, plans: Optional[Sequence[str]] = None) -> None:
        self.kicker.setText(kicker)
        self.count.setText(count)
        self.sub.setText(sub)
        self.ring.set_value(ring_value)
        self.ring.set_text(ring_title, ring_sub)
        if plans is not None:
            for lbl, text in zip(self.plan_labels, plans):
                lbl.setText(text)


class FilterCard(QFrame):
    """总览页的护眼模式快捷卡：开关 / 数值 / 渐变滑块 / 预设。"""

    toggled = Signal(bool)
    percent_changed = Signal(int)
    preset_picked = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setMinimumHeight(238)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 14)
        root.setSpacing(4)

        top = QHBoxLayout()
        top.addWidget(make_label("护眼模式", obj="cardTitle"))
        top.addStretch(1)
        self.toggle = ToggleSwitch(False)
        self.toggle.setAccessibleName("护眼模式开关")
        top.addWidget(self.toggle)
        root.addLayout(top)
        root.addSpacing(4)

        value_row = QHBoxLayout()
        value_row.setSpacing(8)
        self.pct = make_label("0%", size=42, weight=700, numeric=True, color="ink")
        value_row.addWidget(self.pct)
        value_row.addWidget(make_label("防蓝光强度", obj="caption"), 0,
                            Qt.AlignmentFlag.AlignBottom)
        value_row.addStretch(1)
        root.addLayout(value_row)

        self.slider = GradientSlider(0)
        root.addWidget(self.slider)

        chips_row = QHBoxLayout()
        chips_row.setSpacing(8)
        self.chips = {}
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for pct, name in config.BLUE_PRESETS:
            chip = make_button(f"{name} {pct}%", "chip", height=28)
            chip.setCheckable(True)
            chip.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            chip.setAccessibleName(f"护眼模式预设：{name} {pct}%")
            self.group.addButton(chip, pct)
            self.chips[pct] = chip
            chips_row.addWidget(chip)
            chip.clicked.connect(lambda _checked=False, p=pct: self.preset_picked.emit(p))
        chips_row.addStretch(1)
        root.addLayout(chips_row)
        root.addStretch(1)

        self.foot = make_label("已关闭 · 拖动滑块即可开启", obj="caption")
        root.addWidget(self.foot)

        self.toggle.toggled.connect(self.toggled.emit)
        self.slider.valueChanged.connect(lambda v: self.percent_changed.emit(int(v)))

    def set_state(self, enabled: bool, percent: int) -> None:
        percent = max(0, min(100, int(percent)))
        self.toggle.blockSignals(True)
        self.toggle.setChecked(bool(enabled))
        self.toggle.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setValue(percent)
        self.slider.blockSignals(False)
        self.pct.setText(f"{percent}%")
        for pct, chip in self.chips.items():
            chip.blockSignals(True)
            chip.setChecked(bool(enabled) and percent == pct)
            chip.blockSignals(False)
        if enabled and percent > 0:
            self.foot.setText(f"等效色温 ≈ {equiv_kelvin(percent):,} K · 已覆盖全部屏幕")
        else:
            self.foot.setText("已关闭 · 拖动滑块即可开启")


class RhythmCard(QFrame):
    """接下来三次提醒的时间表（按当前计划推算）。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setMinimumHeight(128)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(make_label("接下来的节律", obj="cardTitle"))
        top.addStretch(1)
        top.addWidget(make_label("按当前计划推算", obj="caption"))
        root.addLayout(top)

        self.rows_widget = QWidget()
        self.rows_layout = QHBoxLayout(self.rows_widget)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(14)
        root.addWidget(self.rows_widget)
        root.addStretch(1)

    def set_items(self, items: Sequence[Tuple[str, str, str]]) -> None:
        clear_layout(self.rows_layout)
        if not items:
            hint = make_label("所有提醒均已关闭。到「休息计划」重新开启任意一档。", obj="caption")
            self.rows_layout.addWidget(hint)
            self.rows_layout.addStretch(1)
            return
        for idx, (time_text, title, caption) in enumerate(items):
            if idx > 0:
                sep = QFrame()
                sep.setFixedSize(1, 44)
                sep.setStyleSheet("background: #ECE6DC;")
                self.rows_layout.addWidget(sep, 0, Qt.AlignmentFlag.AlignVCenter)
            block = QVBoxLayout()
            block.setSpacing(1)
            block.addWidget(make_label(time_text, size=19, weight=700, numeric=True, color="pine"))
            block.addWidget(make_label(title, size=13, weight=600, color="ink"))
            block.addWidget(make_label(caption, obj="micro"))
            self.rows_layout.addLayout(block)
        self.rows_layout.addStretch(1)


class TipCard(QFrame):
    """循证小贴士卡。"""

    link_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("tintPine")
        self.setMinimumHeight(128)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 12)
        root.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(IconChip("leaf", "pine", "#D3E6DF", 28, 15, 9))
        top.addWidget(make_label("循证小贴士", obj="caption"))
        top.addStretch(1)
        root.addLayout(top)
        root.addWidget(make_label("蓝光过滤不是护眼主力", size=15, weight=700, color="ink"))
        body = make_label(
            "AAO 指出：视疲劳来自用眼方式，而不是屏幕蓝光。规律远眺、眨眼和休息才是关键。",
            size=12, color="ink_2", wrap=True,
        )
        root.addWidget(body)
        root.addStretch(1)
        link = make_button("查看依据", "linkBtn", "arrow_up_right", "pine", height=26)
        link.setAccessibleName("查看护眼科普与来源")
        link.clicked.connect(self.link_clicked.emit)
        root.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)


class HourlyStrip(QWidget):
    """今日 24 小时用眼分布柱条。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._hourly = [0] * 24
        self._current_hour = datetime.now().hour
        self.setFixedHeight(74)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("今日每小时用眼分布")

    def set_data(self, hourly, current_hour: Optional[int] = None) -> None:
        if isinstance(hourly, list):
            values = [max(0, int(v or 0)) for v in hourly[:24]]
            self._hourly = values + [0] * (24 - len(values))
        if current_hour is not None:
            self._current_hour = int(current_hour)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        bottom = h - 20.0
        top = 4.0
        plot_h = max(4.0, bottom - top)
        n = 24
        slot = w / n
        max_sec = max(max(self._hourly), 60)
        for i in range(n):
            sec = self._hourly[i]
            bw = min(18.0, max(5.0, slot * 0.52))
            x = slot * (i + 0.5) - bw / 2.0
            if sec > 0:
                bh = max(4.0, plot_h * min(1.0, sec / max_sec))
                color = QColor("#B26E12") if i == self._current_hour else QColor("#3E8273")
            else:
                bh = 3.0
                color = QColor("#E6E0D5")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(x, bottom - bh, bw, bh),
                                    min(4.0, bw / 2.0), min(4.0, bw / 2.0))
        painter.setFont(make_font(11, 500))
        painter.setPen(qcolor("ink_3"))
        for hour in (0, 6, 12, 18):
            x = slot * (hour + 0.5)
            painter.drawText(
                QRectF(x - 32, bottom + 4, 64, 16),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                f"{hour:02d}:00",
            )
        painter.drawText(
            QRectF(w - 64, bottom + 4, 64, 16),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            "24:00",
        )


class HourlyCard(QFrame):
    """总览页第三行：今日用眼分布卡。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 12, 20, 10)
        root.setSpacing(2)
        top = QHBoxLayout()
        top.addWidget(make_label("今日用眼分布", obj="cardTitle"))
        top.addStretch(1)
        self.caption = make_label("", obj="caption")
        top.addWidget(self.caption)
        root.addLayout(top)
        self.strip = HourlyStrip()
        root.addWidget(self.strip)

    def set_data(self, rec: dict) -> None:
        raw = rec.get("hourly_sec", [0] * 24)
        hourly = raw if isinstance(raw, list) else [0] * 24
        values = [max(0, int(v or 0)) for v in hourly[:24]]
        values += [0] * (24 - len(values))
        self.strip.set_data(values, datetime.now().hour)
        active = int(rec.get("active_sec", 0) or 0)
        if active <= 0 or not any(v > 0 for v in values):
            self.caption.setText("开始用眼后，这里会出现每小时的分布")
            return
        peak = max(range(24), key=lambda i: values[i])
        self.caption.setText(
            f"高峰 {peak:02d}:00–{(peak + 1) % 24:02d}:00 · 今日共 {config.fmt_hm(active)}"
        )


class DashboardPage(Page):
    pause_clicked = Signal()
    eye_clicked = Signal()
    filter_toggled = Signal(bool)
    filter_percent_changed = Signal(int)
    filter_preset = Signal(int)
    goto_page = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._wide: Optional[bool] = None

        header, self.title_label, self.sub_label = page_header(
            "下午好，今天也要好好看世界", "正在读取今日节律…"
        )
        self.btn_pause = make_button("暂停 30 分钟", "ghost", "pause", height=38)
        self.btn_eye = make_button("立即远眺", "primary", "eye", height=38)
        self.btn_pause.setToolTip("暂停全部提醒 30 分钟，可随时继续")
        header.addWidget(self.btn_pause, 0, Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(self.btn_eye, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addLayout(header)

        self.hero = HeroCard()
        self.filter_card = FilterCard()
        self.stats = [
            StatCard("monitor", "pine", "pine_soft", "今日用眼", "0 分钟", "只统计在座且未休息的时间"),
            StatCard("eye", "pine", "pine_soft", "完成远眺", "0 次", "目标：每 20 分钟一次"),
            StatCard("timer", "amber_deep", "amber_soft", "完成休息", "0 次", "离开屏幕，休息 5 分钟"),
            StatCard("walk", "coral_deep", "coral_soft", "起身活动", "0 次", "打断久坐，走一走"),
        ]
        self.stats_wrap = QWidget()
        self.stats_grid = QGridLayout(self.stats_wrap)
        self.stats_grid.setContentsMargins(0, 0, 0, 0)
        self.stats_grid.setSpacing(14)

        self.rhythm = RhythmCard()
        self.tip = TipCard()
        self.hourly = HourlyCard()
        self.bottom_wrap = QWidget()
        self.bottom_grid = QGridLayout(self.bottom_wrap)
        self.bottom_grid.setContentsMargins(0, 0, 0, 0)
        self.bottom_grid.setSpacing(14)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(14)
        self.body.addLayout(self.grid)
        self.body.addStretch(1)

        self.btn_pause.clicked.connect(self.pause_clicked.emit)
        self.btn_eye.clicked.connect(self.eye_clicked.emit)
        self.filter_card.toggled.connect(self.filter_toggled.emit)
        self.filter_card.percent_changed.connect(self.filter_percent_changed.emit)
        self.filter_card.preset_picked.connect(self.filter_preset.emit)
        self.tip.link_clicked.connect(lambda: self.goto_page.emit("learn"))

    # ---- 响应式 ----
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow(self.width())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._reflow(self.width())

    def _reflow(self, width: float) -> None:
        wide = width >= 980
        if wide == self._wide:
            return
        self._wide = wide
        for widget in (self.hero, self.filter_card, self.stats_wrap, self.bottom_wrap, self.hourly):
            self.grid.removeWidget(widget)
        for i in range(2):
            self.grid.setColumnStretch(i, 0)
        for i in range(5):
            self.grid.setRowStretch(i, 0)
        for widget in self.stats:
            self.stats_grid.removeWidget(widget)
        for widget in (self.rhythm, self.tip):
            self.bottom_grid.removeWidget(widget)
        for i in range(4):
            self.stats_grid.setColumnStretch(i, 0)
        for i in range(2):
            self.bottom_grid.setColumnStretch(i, 0)

        if wide:
            self.grid.setColumnStretch(0, 13)
            self.grid.setColumnStretch(1, 9)
            self.grid.addWidget(self.hero, 0, 0)
            self.grid.addWidget(self.filter_card, 0, 1)
            self.grid.addWidget(self.stats_wrap, 1, 0, 1, 2)
            self.grid.addWidget(self.bottom_wrap, 2, 0, 1, 2)
            self.grid.addWidget(self.hourly, 3, 0, 1, 2)
            for i, card in enumerate(self.stats):
                self.stats_grid.addWidget(card, 0, i)
                self.stats_grid.setColumnStretch(i, 1)
            self.bottom_grid.setColumnStretch(0, 13)
            self.bottom_grid.setColumnStretch(1, 9)
            self.bottom_grid.addWidget(self.rhythm, 0, 0)
            self.bottom_grid.addWidget(self.tip, 0, 1)
        else:
            self.grid.setColumnStretch(0, 1)
            self.grid.addWidget(self.hero, 0, 0)
            self.grid.addWidget(self.filter_card, 1, 0)
            self.grid.addWidget(self.stats_wrap, 2, 0)
            self.grid.addWidget(self.bottom_wrap, 3, 0)
            self.grid.addWidget(self.hourly, 4, 0)
            for i, card in enumerate(self.stats):
                self.stats_grid.addWidget(card, i // 2, i % 2)
                self.stats_grid.setColumnStretch(i % 2, 1)
            self.bottom_grid.setColumnStretch(0, 1)
            self.bottom_grid.addWidget(self.rhythm, 0, 0)
            self.bottom_grid.addWidget(self.tip, 1, 0)

    # ---- 更新接口 ----
    def update_header(self, title: str, sub: str, paused: bool) -> None:
        self.title_label.setText(title)
        self.sub_label.setText(sub)
        if paused:
            self.btn_pause.setText("继续计时")
            self.btn_pause.setIcon(icons.make_icon("play", hex_of("ink_2"), 16, 1.8))
        else:
            self.btn_pause.setText("暂停 30 分钟")
            self.btn_pause.setIcon(icons.make_icon("pause", hex_of("ink_2"), 16, 1.8))

    def update_hero(self, kicker: str, count: str, sub: str, ring_value: float,
                    ring_title: str, ring_sub: str, plans: Sequence[str]) -> None:
        self.hero.set_state(kicker, count, sub, ring_value, ring_title, ring_sub, plans)

    def update_filter(self, enabled: bool, percent: int) -> None:
        self.filter_card.set_state(enabled, percent)

    def update_stats(self, rec: dict) -> None:
        active = int(rec.get("active_sec", 0) or 0)
        self.stats[0].set_value(config.fmt_hm(active) if active else "0 分钟",
                                "只统计在座且未休息的时间")
        eye_done = int(rec.get("eye_done", 0) or 0)
        eye_skip = int(rec.get("eye_skipped", 0) or 0)
        self.stats[1].set_value(f"{eye_done} 次",
                                f"跳过 {eye_skip} 次" if eye_skip else "目标：每 20 分钟一次")
        rest_done = int(rec.get("rest_done", 0) or 0)
        rest_skip = int(rec.get("rest_skipped", 0) or 0)
        self.stats[2].set_value(f"{rest_done} 次",
                                f"跳过 {rest_skip} 次" if rest_skip else "离开屏幕，休息 5 分钟")
        move_done = int(rec.get("move_done", 0) or 0)
        move_skip = int(rec.get("move_skipped", 0) or 0)
        self.stats[3].set_value(f"{move_done} 次",
                                f"跳过 {move_skip} 次" if move_skip else "打断久坐，走一走")
        self.hourly.set_data(rec)

    def update_rhythm(self, items: Sequence[Tuple[str, str, str]]) -> None:
        self.rhythm.set_items(items)


# ---------------------------------------------------------------------------
# 护眼模式页
# ---------------------------------------------------------------------------
