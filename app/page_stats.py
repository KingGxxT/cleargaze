"""清眸页面：数据与节律 Stats（由 app/pages.py 拆分；共享基类见 page_base.py）。"""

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


_KIND_ICON = {"eye": "eye", "rest": "timer", "move": "walk"}
_KIND_COLOR = {"eye": "pine", "rest": "amber_deep", "move": "coral_deep"}


class LogRow(QWidget):
    def __init__(self, event: dict, parent: Optional[QWidget] = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 5, 0, 5)
        layout.setSpacing(10)
        ts = int(event.get("t", 0))
        time_text = datetime.fromtimestamp(ts).strftime("%H:%M")
        time_label = make_label(time_text, size=13, weight=700, numeric=True, color="ink_2")
        time_label.setFixedWidth(48)
        layout.addWidget(time_label)
        kind = event.get("kind", "eye")
        chip = IconChip(_KIND_ICON.get(kind, "eye"), _KIND_COLOR.get(kind, "pine"),
                        {"eye": "pine_soft", "rest": "amber_soft", "move": "coral_soft"}.get(kind, "pine_soft"),
                        26, 14, 8)
        layout.addWidget(chip)
        layout.addWidget(make_label(config.KIND_LABELS.get(kind, kind), size=13, weight=600, color="ink"))
        layout.addStretch(1)
        done = event.get("status") == "done"
        status = QLabel("完成" if done else "跳过")
        if done:
            status.setStyleSheet("background: #E4EFEA; color: #1D5A4C; border-radius: 9px; "
                                 "padding: 3px 10px; font-size: 11px; font-weight: 700;")
        else:
            status.setStyleSheet("background: #EFE9DE; color: #5F6F67; border-radius: 9px; "
                                 "padding: 3px 10px; font-size: 11px; font-weight: 700;")
        layout.addWidget(status)


class StatsPage(Page):
    eye_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._wide: Optional[bool] = None
        header, self.title_label, self.sub_label = page_header(
            "数据与节律", "只保存在这台电脑上 · 不联网、不上传。"
        )
        chip = QFrame()
        chip.setObjectName("tintPine")
        cl = QHBoxLayout(chip)
        cl.setContentsMargins(10, 4, 10, 4)
        cl.setSpacing(6)
        cl.addWidget(IconWidget("shield", "pine", 14, 1.8))
        cl.addWidget(make_label("本地数据", size=12, weight=700, color="pine"))
        header.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addLayout(header)

        self.stats = [
            StatCard("monitor", "pine", "pine_soft", "今日用眼", "0 分钟", "在座且未休息的时长"),
            StatCard("eye", "pine", "pine_soft", "完成远眺", "0 次", "完成即记录"),
            StatCard("timer", "amber_deep", "amber_soft", "完成休息", "0 次", "完成即记录"),
            StatCard("walk", "coral_deep", "coral_soft", "起身活动", "0 次", "完成即记录"),
        ]
        self.stats_wrap = QWidget()
        self.stats_grid = QGridLayout(self.stats_wrap)
        self.stats_grid.setContentsMargins(0, 0, 0, 0)
        self.stats_grid.setSpacing(14)

        # 周图表卡
        self.chart_card = QFrame()
        self.chart_card.setObjectName("card")
        cl2 = QVBoxLayout(self.chart_card)
        cl2.setContentsMargins(20, 14, 20, 12)
        cl2.setSpacing(4)
        ct = QHBoxLayout()
        ct.addWidget(make_label("近 7 日用眼时长", obj="cardTitle"))
        ct.addStretch(1)
        self.chart_avg = make_label("", obj="caption")
        ct.addWidget(self.chart_avg)
        cl2.addLayout(ct)
        self.chart = WeeklyChart()
        self.chart.setMinimumHeight(196)
        cl2.addWidget(self.chart)
        cl2.addWidget(make_label("柱状图为应用记录的屏幕使用时长（在座且未休息的时间）。", obj="micro"))

        # 完成率卡
        self.rate_card = QFrame()
        self.rate_card.setObjectName("card")
        rl = QVBoxLayout(self.rate_card)
        rl.setContentsMargins(20, 14, 20, 14)
        rl.setSpacing(10)
        rt = QHBoxLayout()
        rt.addWidget(make_label("今日完成率", obj="cardTitle"))
        rt.addStretch(1)
        rt.addWidget(make_label("完成 ÷ 已响应", obj="caption"))
        rl.addLayout(rt)
        self._rate_ui = {}
        for kind in config.KINDS:
            block = QVBoxLayout()
            block.setSpacing(5)
            top = QHBoxLayout()
            top.setSpacing(6)
            top.addWidget(IconWidget(_KIND_ICON[kind], _KIND_COLOR[kind], 15, 1.8))
            top.addWidget(make_label(config.KIND_LABELS[kind], size=13, weight=600, color="ink"))
            top.addStretch(1)
            value_label = make_label("—", size=13, weight=700, numeric=True, color="ink")
            top.addWidget(value_label)
            block.addLayout(top)
            bar = SlimProgress(0.0, _KIND_COLOR[kind], 8)
            block.addWidget(bar)
            rl.addLayout(block)
            self._rate_ui[kind] = (value_label, bar)
        rl.addWidget(make_divider())
        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        self.week_done_value = make_label("0 次", size=20, weight=700, numeric=True, color="ink")
        self.longest_value = make_label("0 分钟", size=20, weight=700, numeric=True, color="ink")
        for value_label, title in ((self.week_done_value, "本周完成提醒"),
                                   (self.longest_value, "今日最长连续用眼")):
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(make_label(title, obj="micro"))
            col.addWidget(value_label)
            bottom.addLayout(col)
            bottom.addStretch(1)
        rl.addLayout(bottom)

        # 今日记录卡
        self.log_card = QFrame()
        self.log_card.setObjectName("card")
        ll = QVBoxLayout(self.log_card)
        ll.setContentsMargins(20, 14, 20, 12)
        ll.setSpacing(4)
        lt = QHBoxLayout()
        lt.addWidget(make_label("今日记录", obj="cardTitle"))
        lt.addStretch(1)
        self.log_count = make_label("", obj="caption")
        lt.addWidget(self.log_count)
        ll.addLayout(lt)
        self.log_rows_widget = QWidget()
        self.log_rows = QVBoxLayout(self.log_rows_widget)
        self.log_rows.setContentsMargins(0, 0, 0, 0)
        self.log_rows.setSpacing(0)
        ll.addWidget(self.log_rows_widget)

        # 空状态卡
        self.empty_card = QFrame()
        self.empty_card.setObjectName("card")
        el = QVBoxLayout(self.empty_card)
        el.setContentsMargins(24, 36, 24, 36)
        el.setSpacing(10)
        el.addStretch(1)
        chip_wrap = QHBoxLayout()
        chip_wrap.addStretch(1)
        chip_wrap.addWidget(IconChip("eye", "pine", "pine_soft", 68, 34, 22))
        chip_wrap.addStretch(1)
        el.addLayout(chip_wrap)
        el.addWidget(make_label("今天还没有用眼记录", size=20, weight=700, color="ink",
                                align=ALIGN_CENTER))
        el.addWidget(make_label(
            "开始第一个 20 分钟专注周期。远眺、休息与起身活动都会自动记录在这里。",
            size=13, color="ink_2", wrap=True, align=ALIGN_CENTER,
        ))
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.empty_btn = make_button("立即远眺 20 秒", "primary", "eye", height=40)
        self.empty_btn.clicked.connect(self.eye_clicked.emit)
        btn_row.addWidget(self.empty_btn)
        btn_row.addStretch(1)
        el.addSpacing(4)
        el.addLayout(btn_row)
        el.addWidget(make_label("只保存在本机 · 不需要账号", obj="micro", align=ALIGN_CENTER))
        el.addStretch(1)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(14)
        self.body.addLayout(self.grid, 1)
        self._is_empty: Optional[bool] = None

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
        for widget in (self.stats_wrap, self.chart_card, self.rate_card,
                       self.log_card, self.empty_card):
            self.grid.removeWidget(widget)
        for card in self.stats:
            self.stats_grid.removeWidget(card)
        for i in range(2):
            self.grid.setColumnStretch(i, 0)
        for i in range(4):
            self.stats_grid.setColumnStretch(i, 0)
        if wide:
            self.grid.setColumnStretch(0, 13)
            self.grid.setColumnStretch(1, 9)
            self.grid.addWidget(self.stats_wrap, 0, 0, 1, 2)
            self.grid.addWidget(self.chart_card, 1, 0)
            self.grid.addWidget(self.rate_card, 1, 1)
            self.grid.addWidget(self.log_card, 2, 0, 1, 2)
            self.grid.addWidget(self.empty_card, 3, 0, 1, 2)
            for i, card in enumerate(self.stats):
                self.stats_grid.addWidget(card, 0, i)
                self.stats_grid.setColumnStretch(i, 1)
        else:
            self.grid.setColumnStretch(0, 1)
            self.grid.addWidget(self.stats_wrap, 0, 0)
            self.grid.addWidget(self.chart_card, 1, 0)
            self.grid.addWidget(self.rate_card, 2, 0)
            self.grid.addWidget(self.log_card, 3, 0)
            self.grid.addWidget(self.empty_card, 4, 0)
            for i, card in enumerate(self.stats):
                self.stats_grid.addWidget(card, i // 2, i % 2)
                self.stats_grid.setColumnStretch(i % 2, 1)

    def set_data(self, rec: dict, days: dict, plan: Optional[dict] = None) -> None:
        series = engine.week_series(days, date.today(), 7)
        active = int(rec.get("active_sec", 0) or 0)
        self.stats[0].set_value(config.fmt_hm(active) if active else "0 分钟",
                                "在座且未休息的时长")
        for idx, kind in enumerate(config.KINDS, start=1):
            done = int(rec.get(f"{kind}_done", 0) or 0)
            skipped = int(rec.get(f"{kind}_skipped", 0) or 0)
            cap = f"跳过 {skipped} 次" if skipped else "完成即记录"
            self.stats[idx].set_value(f"{done} 次", cap)

        week_total = sum(int(d.get("active_sec", 0) or 0) for d in series)
        week_avg = week_total // 7
        self.chart_avg.setText(f"日均 {config.fmt_hm(week_avg)} · 本周 {config.fmt_hm(week_total)}")
        self.chart.set_data(series)

        for kind in config.KINDS:
            done = int(rec.get(f"{kind}_done", 0) or 0)
            skipped = int(rec.get(f"{kind}_skipped", 0) or 0)
            total = done + skipped
            ratio = (done / total) if total else 0.0
            value_label, bar = self._rate_ui[kind]
            value_label.setText(f"{done} / {total}" if total else "—")
            bar.set_value(ratio)
        self.week_done_value.setText(f"{sum(int(d.get('done', 0) or 0) for d in series)} 次")
        longest = int(rec.get("longest_focus_sec", 0) or 0)
        self.longest_value.setText(config.fmt_hm(longest) if longest else "0 分钟")

        clear_layout(self.log_rows)
        events = list(rec.get("events", []) or [])[-6:]
        if not events:
            self.log_rows.addWidget(make_label("今天还没有提醒记录。完成一次远眺或休息后，会出现在这里。",
                                               obj="caption"))
        else:
            for event in reversed(events):
                self.log_rows.addWidget(LogRow(event))
        self.log_count.setText(f"最近 {len(events)} 条")

        is_empty = (active == 0 and week_total == 0 and not rec.get("events")
                    and all(int(rec.get(f"{k}_done", 0) or 0) == 0 for k in config.KINDS))
        if is_empty != self._is_empty:
            self._is_empty = is_empty
            if is_empty:
                self.chart_card.setVisible(False)
                self.rate_card.setVisible(False)
                self.log_card.setVisible(False)
                self.empty_card.setVisible(True)
            else:
                self.chart_card.setVisible(True)
                self.rate_card.setVisible(True)
                self.log_card.setVisible(True)
                self.empty_card.setVisible(False)


# ---------------------------------------------------------------------------
# 护眼科普页
# ---------------------------------------------------------------------------
