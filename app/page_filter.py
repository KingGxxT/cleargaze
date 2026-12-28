"""清眸页面：护眼模式 Filter（由 app/pages.py 拆分；共享基类见 page_base.py）。"""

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


_SEGMENT_NAMES = ("白天", "傍晚", "夜间")
_SEGMENT_COLORS = ("#7FA8C4", "#E8A23A", "#C07A45")


class SegRow(QFrame):
    def __init__(self, index: int, seg: dict, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("segRow")
        self.setProperty("active", False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 12, 8)
        layout.setSpacing(10)
        layout.addWidget(_dot(_SEGMENT_COLORS[index % 3], 10))
        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        text_col.addWidget(make_label(_SEGMENT_NAMES[index % 3], size=13, weight=700, color="ink"))
        self.time_label = make_label(f"{seg['start']:02d}:00 – {seg['end']:02d}:00", obj="micro")
        text_col.addWidget(self.time_label)
        layout.addLayout(text_col)
        layout.addStretch(1)
        self.value_label = make_label(f"{seg['percent']}%", size=18, weight=700, numeric=True,
                                      color="ink")
        layout.addWidget(self.value_label)

    def set_value(self, percent: int) -> None:
        self.value_label.setText(f"{int(percent)}%")

    def set_active(self, active: bool) -> None:
        if bool(self.property("active")) != bool(active):
            self.setProperty("active", bool(active))
            repolish(self)


class FilterPage(Page):
    toggled = Signal(bool)
    percent_changed = Signal(int)
    preset_picked = Signal(int)
    auto_toggled = Signal(bool)
    goto_learn = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._wide: Optional[bool] = None
        header, self.title_label, self.sub_label = page_header(
            "护眼模式", "把屏幕调暖一点。傍晚之后，它比白天更有意义。"
        )
        self.body.addLayout(header)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(14)
        self.body.addLayout(self.grid, 1)

        # ---------------- 左：主控制卡 ----------------
        self.main_card = QFrame()
        self.main_card.setObjectName("card")
        left = QVBoxLayout(self.main_card)
        left.setContentsMargins(24, 18, 24, 18)
        left.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(make_label("防蓝光强度", obj="cardTitle"))
        top.addWidget(make_label("0–100% · 实时作用于全部屏幕", obj="caption"))
        top.addStretch(1)
        top.addWidget(make_label("护眼模式", obj="caption"))
        self.toggle = ToggleSwitch(False)
        self.toggle.setAccessibleName("护眼模式开关")
        top.addWidget(self.toggle)
        left.addLayout(top)

        value_row = QHBoxLayout()
        value_row.setSpacing(10)
        self.pct = make_label("0%", size=48, weight=700, numeric=True, color="ink")
        value_row.addWidget(self.pct)
        self.kelvin = make_label("等效色温 ≈ 6,500 K", obj="caption")
        value_row.addWidget(self.kelvin, 0, Qt.AlignmentFlag.AlignBottom)
        value_row.addStretch(1)
        left.addLayout(value_row)

        self.preview = FilterPreview(0)
        left.addWidget(self.preview)

        self.slider = GradientSlider(0)
        left.addWidget(self.slider)
        ticks = QHBoxLayout()
        ticks.setContentsMargins(11, 0, 11, 0)
        for i, text in enumerate(("0 · 关闭", "25", "50", "75", "100 · 最强")):
            if i:
                ticks.addStretch(1)
            ticks.addWidget(make_label(text, obj="micro"))
        left.addLayout(ticks)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.chips = {}
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for pct, name in config.BLUE_PRESETS:
            chip = make_button(f"{name} {pct}%", "chip", height=30)
            chip.setCheckable(True)
            chip.setAccessibleName(f"护眼模式预设：{name} {pct}%")
            self.group.addButton(chip, pct)
            self.chips[pct] = chip
            row.addWidget(chip)
            chip.clicked.connect(lambda _c=False, p=pct: self.preset_picked.emit(p))
        row.addStretch(1)
        self.btn_off = make_button("关闭", "ghost", height=30)
        self.btn_off.setToolTip("关闭护眼模式（强度归零）")
        self.btn_off.clicked.connect(lambda: self.preset_picked.emit(0))
        row.addWidget(self.btn_off)
        left.addLayout(row)

        self.edit_note = make_label("拖动滑块或选择预设，立即生效。", obj="caption")
        left.addWidget(self.edit_note)
        self.note = make_label(
            "强度为 0 时自动关闭。设计、修图等对色工作时建议关闭，或把强度调到 10% 以下。",
            obj="caption", wrap=True,
        )
        left.addWidget(self.note)

        # ---------------- 右：时段 / 依据 / 建议 ----------------
        self.right_wrap = QWidget()
        right = QVBoxLayout(self.right_wrap)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(14)

        sched = QFrame()
        sched.setObjectName("card")
        sl = QVBoxLayout(sched)
        sl.setContentsMargins(20, 16, 20, 14)
        sl.setSpacing(6)
        s_top = QHBoxLayout()
        s_top.addWidget(make_label("按时段自动调节", obj="cardTitle"))
        s_top.addStretch(1)
        self.auto_toggle = ToggleSwitch(False)
        self.auto_toggle.setAccessibleName("按时段自动调节开关")
        s_top.addWidget(self.auto_toggle)
        sl.addLayout(s_top)
        sl.addWidget(make_label(
            "开启后按本地时间自动切换强度；拖动左侧滑块，会修改当前时段的百分比。",
            obj="caption", wrap=True,
        ))
        sl.addSpacing(2)
        self.seg_rows: List[SegRow] = []
        for i, seg in enumerate(config.DEFAULT_SCHEDULE):
            row_widget = SegRow(i, seg)
            self.seg_rows.append(row_widget)
            sl.addWidget(row_widget)
        sl.addWidget(make_label("默认 07–18 时 15%，18–22 时 35%，22–07 时 50%。", obj="micro", wrap=True))
        right.addWidget(sched)

        evid = QFrame()
        evid.setObjectName("tintAmber")
        el = QVBoxLayout(evid)
        el.setContentsMargins(20, 14, 20, 12)
        el.setSpacing(3)
        kick = make_label("先弄清楚", size=11, weight=700, color="amber_deep")
        el.addWidget(kick)
        el.addWidget(make_label("防蓝光 ≠ 防近视", size=17, weight=700, color="ink"))
        el.addWidget(make_label(
            "AAO 指出：没有证据表明屏幕蓝光会伤害眼睛，视疲劳来自用眼方式；Cochrane 2023 "
            "（17 项 RCT）也未发现蓝光过滤镜片能短期减轻视疲劳。",
            size=12, color="ink_2", wrap=True,
        ))
        el.addSpacing(2)
        link = make_button("查看完整依据", "linkBtn", "arrow_up_right", "amber_deep", height=28)
        link.clicked.connect(self.goto_learn.emit)
        el.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)
        right.addWidget(evid)

        tips = QFrame()
        tips.setObjectName("cardSoft")
        tl = QVBoxLayout(tips)
        tl.setContentsMargins(20, 12, 20, 12)
        tl.setSpacing(6)
        tl.addWidget(make_label("什么时候用", obj="cardTitle"))
        for text in (
            "傍晚后开启更有意义；睡前 2–3 小时尽量少看屏幕。",
            "对色、修图时关闭，或把强度调到 10% 以下。",
            "别把滤光当休息：每 20 分钟抬头远眺 6 米外。",
        ):
            line = QHBoxLayout()
            line.setSpacing(8)
            line.addWidget(_dot("pine", 5), 0, Qt.AlignmentFlag.AlignTop)
            line.addWidget(make_label(text, size=12, color="ink_2", wrap=True), 1)
            tl.addLayout(line)
        right.addWidget(tips)
        right.addStretch(1)

        # 信号
        self.toggle.toggled.connect(self.toggled.emit)
        self.slider.valueChanged.connect(lambda v: self.percent_changed.emit(int(v)))
        self.auto_toggle.toggled.connect(self.auto_toggled.emit)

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
        self.grid.removeWidget(self.main_card)
        self.grid.removeWidget(self.right_wrap)
        for i in range(2):
            self.grid.setColumnStretch(i, 0)
        if wide:
            self.grid.setColumnStretch(0, 13)
            self.grid.setColumnStretch(1, 9)
            self.grid.addWidget(self.main_card, 0, 0, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(self.right_wrap, 0, 1, Qt.AlignmentFlag.AlignTop)
        else:
            self.grid.setColumnStretch(0, 1)
            self.grid.addWidget(self.main_card, 0, 0, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(self.right_wrap, 1, 0, Qt.AlignmentFlag.AlignTop)

    def set_state(self, enabled: bool, percent: int, auto_schedule: bool,
                  schedule: Sequence[dict]) -> None:
        percent = max(0, min(100, int(percent)))
        self.toggle.blockSignals(True)
        self.toggle.setChecked(bool(enabled))
        self.toggle.blockSignals(False)
        self.auto_toggle.blockSignals(True)
        self.auto_toggle.setChecked(bool(auto_schedule))
        self.auto_toggle.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setValue(percent)
        self.slider.blockSignals(False)
        self.pct.setText(f"{percent}%")
        self.preview.set_percent(percent)
        kelvin = equiv_kelvin(percent)
        self.kelvin.setText(f"等效色温 ≈ {kelvin:,} K" if enabled and percent > 0
                            else "等效色温 ≈ 6,500 K（未开启）")
        for pct, chip in self.chips.items():
            chip.blockSignals(True)
            chip.setChecked(bool(enabled) and percent == pct)
            chip.blockSignals(False)

        hour = datetime.now().hour
        active_idx = config.schedule_segment_index(list(schedule), hour) if auto_schedule else -1
        for i, row in enumerate(self.seg_rows):
            if i < len(schedule):
                row.set_value(int(schedule[i]["percent"]))
                row.time_label.setText(
                    f"{int(schedule[i]['start']):02d}:00 – {int(schedule[i]['end']):02d}:00"
                )
                row.set_active(i == active_idx)
        if auto_schedule and 0 <= active_idx < len(schedule):
            seg = schedule[active_idx]
            self.edit_note.setText(
                f"自动时段已开启 · 当前编辑「{_SEGMENT_NAMES[active_idx]} "
                f"{int(seg['start']):02d}:00–{int(seg['end']):02d}:00」的强度"
            )
        else:
            self.edit_note.setText("拖动滑块或选择预设，立即生效。")
        self.btn_off.setEnabled(bool(enabled) or percent > 0)


# ---------------------------------------------------------------------------
# 休息计划页
# ---------------------------------------------------------------------------
