"""清眸页面：休息计划 Plan（由 app/pages.py 拆分；共享基类见 page_base.py）。"""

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


_PLAN_META = {
    "eye": {
        "icon": "eye", "fg": "pine", "bg": "pine_soft", "kicker": "20-20-20 法则",
        "title": "远眺", "desc": "抬头望向 6 米（20 英尺）外，至少 20 秒；顺便缓慢眨眼 5 次。",
        "evidence": "依据：AOA / AAO / Mayo Clinic 的 20-20-20 法则；国家卫健委科普同推荐。",
    },
    "rest": {
        "icon": "timer", "fg": "amber_deep", "bg": "amber_soft", "kicker": "离开屏幕 · 深度休息",
        "title": "休息", "desc": "闭目或远眺，放松肩膀与后颈；休息结束后三档计时重新开始。",
        "evidence": "依据：连续近距离用眼 >45 分钟为近视危险因素（《近视防治指南（2024 年版）》）；"
                    "5 分钟为产品默认值，学生可参考 30 分钟 / 10 分钟。",
    },
    "move": {
        "icon": "walk", "fg": "coral_deep", "bg": "coral_soft", "kicker": "打断久坐",
        "title": "起身活动", "desc": "站起来走一走，接杯水或走到窗边；让肩颈和下肢都动起来。",
        "evidence": "依据：Mayo Clinic 建议每 30 分钟起身；ACP 建议每半小时站立或走动 1–3 分钟。",
    },
}


class PlanCard(QFrame):
    enabled_changed = Signal(bool)
    interval_changed = Signal(int)
    duration_changed = Signal(int)
    preview_clicked = Signal()

    def __init__(self, kind: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.kind = kind
        meta = _PLAN_META[kind]
        self.setObjectName("card")
        self.setMinimumWidth(268)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(IconChip(meta["icon"], meta["fg"], meta["bg"], 38, 20, 12))
        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title_col.addWidget(make_label(meta["title"], size=16, weight=700, color="ink"))
        title_col.addWidget(make_label(meta["kicker"], obj="micro"))
        top.addLayout(title_col)
        top.addStretch(1)
        self.toggle = ToggleSwitch(True)
        self.toggle.setAccessibleName(f"{meta['title']}提醒开关")
        top.addWidget(self.toggle)
        root.addLayout(top)
        root.addWidget(make_divider())

        interval_row = QHBoxLayout()
        interval_row.addWidget(make_label("提醒间隔", obj="caption"))
        interval_row.addStretch(1)
        limits = config.PLAN_LIMITS[kind]
        steps = config.PLAN_STEPS[kind]
        self.interval_stepper = Stepper(
            config.DEFAULT_SETTINGS["plan"][kind]["interval_min"],
            limits["interval_min"][0], limits["interval_min"][1], steps["interval_min"],
            lambda v: f"{int(v)} 分钟",
        )
        self.interval_stepper.btn_minus.setAccessibleName(f"减少{meta['title']}提醒间隔")
        self.interval_stepper.btn_plus.setAccessibleName(f"增加{meta['title']}提醒间隔")
        interval_row.addWidget(self.interval_stepper)
        root.addLayout(interval_row)

        duration_row = QHBoxLayout()
        duration_row.addWidget(make_label("每次时长", obj="caption"))
        duration_row.addStretch(1)
        self.duration_stepper = Stepper(
            config.DEFAULT_SETTINGS["plan"][kind]["duration_sec"],
            limits["duration_sec"][0], limits["duration_sec"][1], steps["duration_sec"],
            config.fmt_duration_cn,
        )
        self.duration_stepper.btn_minus.setAccessibleName(f"减少{meta['title']}时长")
        self.duration_stepper.btn_plus.setAccessibleName(f"增加{meta['title']}时长")
        duration_row.addWidget(self.duration_stepper)
        root.addLayout(duration_row)

        root.addSpacing(2)
        desc = make_label(meta["desc"], size=12, color="ink_2", wrap=True)
        desc.setMinimumHeight(36)
        root.addWidget(desc)
        evid = make_label(meta["evidence"], obj="micro", wrap=True)
        root.addWidget(evid)
        root.addStretch(1)

        bottom = QHBoxLayout()
        self.preview_btn = make_button("预览引导", "ghost", "play", "ink_2", height=32)
        self.preview_btn.setToolTip(f"预览一次「{meta['title']}」引导（不计入统计）")
        self.preview_btn.clicked.connect(self.preview_clicked.emit)
        bottom.addWidget(self.preview_btn)
        bottom.addStretch(1)
        self.fail_hint = make_label("", obj="micro")
        bottom.addWidget(self.fail_hint)
        root.addLayout(bottom)

        self.toggle.toggled.connect(self.enabled_changed.emit)
        self.interval_stepper.valueChanged.connect(self.interval_changed.emit)
        self.duration_stepper.valueChanged.connect(self.duration_changed.emit)

    def set_values(self, interval_min: int, duration_sec: int) -> None:
        self.interval_stepper.set_value(int(interval_min))
        self.duration_stepper.set_value(int(duration_sec))

    def set_enabled_state(self, enabled: bool) -> None:
        self.toggle.blockSignals(True)
        self.toggle.setChecked(bool(enabled))
        self.toggle.blockSignals(False)
        self.interval_stepper.setEnabled(bool(enabled))
        self.duration_stepper.setEnabled(bool(enabled))
        self.preview_btn.setEnabled(True)


def simulate_rhythm(plan: dict, horizon_min: float = 60.0):
    """按当前计划模拟未来 horizon_min 分钟的提醒序列（(kind, start_min, end_min)）。"""
    sched = engine.Scheduler({"plan": copy.deepcopy(plan)}, 0.0)
    events = []
    t = 0.0
    limit = float(horizon_min) * 60.0
    guard = 0
    while guard < 400:
        guard += 1
        due = sched.poll(t)
        if due:
            kind = due[0]
            if not sched.start_break(kind, t):
                break
            duration = sched.duration(kind)
            events.append((kind, t / 60.0, (t + duration) / 60.0))
            t += duration
            sched.finish_break(t)
            continue
        upcoming = [sched.next_due[k] for k in engine.KINDS
                    if sched.enabled(k) and sched.next_due.get(k) is not None]
        if not upcoming:
            break
        nxt = min(upcoming)
        if nxt > limit:
            break
        t = max(t + 0.001, nxt)
    return [(k, s, e) for (k, s, e) in events if s < horizon_min - 0.01]


class RhythmTimeline(QWidget):
    """1 小时节奏时间轴（按当前计划模拟）。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._events: List[Tuple[str, float, float]] = []
        self.setFixedHeight(106)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("一小时提醒节奏预览")

    def set_events(self, events) -> None:
        self._events = list(events)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = float(self.width()), float(self.height())
        left, right = 10.0, 10.0
        axis_y = h - 30.0
        track_w = max(10.0, w - left - right)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#EDE7DC"))
        painter.drawRoundedRect(QRectF(left, axis_y - 3, track_w, 6), 3, 3)

        tick_font = make_font(11, 500)
        for minute in (0, 15, 30, 45, 60):
            x = left + track_w * minute / 60.0
            painter.setPen(QPen(QColor("#D6CFC2"), 1.2))
            painter.drawLine(QPointF(x, axis_y - 4), QPointF(x, axis_y + 4))
            painter.setFont(tick_font)
            painter.setPen(qcolor("ink_3"))
            if minute == 0:
                rect = QRectF(x - 2, axis_y + 8, 44, 16)
                align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
            elif minute == 60:
                rect = QRectF(x - 40, axis_y + 8, 42, 16)
                align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop
            else:
                rect = QRectF(x - 22, axis_y + 8, 44, 16)
                align = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
            painter.drawText(rect, align, f"{minute}′")

        if not self._events:
            painter.setFont(make_font(13, 500))
            painter.setPen(qcolor("ink_3"))
            painter.drawText(QRectF(left, 12, track_w, 32),
                             Qt.AlignmentFlag.AlignCenter,
                             "开启任意一档提醒后，这里会出现节奏预览")
            return

        colors = {"eye": QColor("#1D5A4C"), "rest": QColor("#94570A"), "move": QColor("#A6432E")}
        label_font = make_font(12, 700)
        fm = QFontMetrics(label_font)
        for kind, start, end in self._events:
            x0 = left + track_w * max(0.0, min(60.0, start)) / 60.0
            x1 = left + track_w * max(0.0, min(60.0, min(end, 60.0))) / 60.0
            color = colors.get(kind, QColor("#1D5A4C"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(x0, axis_y - 6, max(10.0, x1 - x0), 12), 6, 6)
            painter.setBrush(QColor("#FFFFFF"))
            painter.setPen(QPen(color, 2.5))
            painter.drawEllipse(QPointF(x0, axis_y), 5.5, 5.5)

            duration_sec = int(round(max(0.0, end - start) * 60.0))
            text = (f"{int(round(start))}′ {config.KIND_LABELS.get(kind, kind)} · "
                    f"{config.fmt_duration_cn(duration_sec)}")
            tw = fm.horizontalAdvance(text)
            cx = min(max(x0, left + tw / 2.0 + 12), left + track_w - tw / 2.0 - 12)
            painter.setPen(QPen(QColor(30, 42, 38, 36), 1.0))
            painter.drawLine(QPointF(x0, axis_y - 8), QPointF(cx, 35))
            pill = QRectF(cx - tw / 2.0 - 10, 8, tw + 20, 26)
            painter.setPen(QPen(QColor(30, 42, 38, 26), 1.0))
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawRoundedRect(pill, 13, 13)
            painter.setPen(qcolor("ink"))
            painter.setFont(label_font)
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)


class RhythmPreviewCard(QFrame):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 8)
        root.setSpacing(2)
        top = QHBoxLayout()
        top.addWidget(make_label("一个小时的节奏预览", obj="cardTitle"))
        top.addStretch(1)
        top.addWidget(make_label("按当前计划模拟前 60 分钟 · 完成后相应计时器归零", obj="caption"))
        root.addLayout(top)
        self.timeline = RhythmTimeline()
        root.addWidget(self.timeline)

    def set_plan(self, plan: dict) -> None:
        self.timeline.set_events(simulate_rhythm(plan, 60.0))


class PlanPage(Page):
    plan_enabled_changed = Signal(str, bool)
    plan_interval_changed = Signal(str, int)
    plan_duration_changed = Signal(str, int)
    preset_picked = Signal(str)
    preview_requested = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._cols: Optional[int] = None
        header, self.title_label, self.sub_label = page_header(
            "休息计划", "把权威建议，变成你的节奏。所有时间都可以调整，改完立即生效。"
        )
        self.body.addLayout(header)

        self.banner = Banner()
        self.body.addWidget(self.banner)

        preset_card = QFrame()
        preset_card.setObjectName("cardSoft")
        pl = QHBoxLayout(preset_card)
        pl.setContentsMargins(16, 10, 16, 10)
        pl.setSpacing(10)
        pl.addWidget(make_label("场景预设", obj="caption"))
        self.preset_chips = {}
        self.preset_group = QButtonGroup(self)
        self.preset_group.setExclusive(False)
        for key, preset in config.PLAN_PRESETS.items():
            chip = make_button(f"{preset['name']} · {preset['hint']}", "chip", height=30)
            chip.setCheckable(True)
            chip.setAccessibleName(f"场景预设：{preset['name']}")
            chip.setToolTip(self._preset_tooltip(key))
            self.preset_group.addButton(chip)
            self.preset_chips[key] = chip
            pl.addWidget(chip)
            chip.clicked.connect(lambda _c=False, k=key: self.preset_picked.emit(k))
        pl.addStretch(1)
        self.custom_label = make_label("当前：自定义", obj="caption")
        pl.addWidget(self.custom_label)
        self.body.addWidget(preset_card)

        self.cards_wrap = QWidget()
        self.cards_grid = QGridLayout(self.cards_wrap)
        self.cards_grid.setContentsMargins(0, 0, 0, 0)
        self.cards_grid.setSpacing(14)
        self.cards = {kind: PlanCard(kind) for kind in config.KINDS}
        self.body.addWidget(self.cards_wrap)
        self.preview_card = RhythmPreviewCard()
        self.body.addWidget(self.preview_card)

        info = QFrame()
        info.setObjectName("cardSoft")
        il = QHBoxLayout(info)
        il.setContentsMargins(16, 10, 16, 10)
        il.setSpacing(18)
        for icon_name, text in (
            ("refresh", "调整后立即生效，并从当前时刻重新计时。"),
            ("check", "完成「休息」或「起身活动」后，相应计时器归零。"),
            ("clock", "键鼠 3 分钟无操作自动暂停计时，回来顺延。"),
        ):
            item = QHBoxLayout()
            item.setSpacing(6)
            item.addWidget(IconWidget(icon_name, "ink_3", 16), 0, Qt.AlignmentFlag.AlignTop)
            lbl = make_label(text, size=12, color="ink_2", wrap=True)
            item.addWidget(lbl, 1)
            il.addLayout(item, 1)
        self.body.addWidget(info)
        self.body.addStretch(1)

        for kind, card in self.cards.items():
            card.enabled_changed.connect(lambda v, k=kind: self.plan_enabled_changed.emit(k, v))
            card.interval_changed.connect(lambda v, k=kind: self.plan_interval_changed.emit(k, v))
            card.duration_changed.connect(lambda v, k=kind: self.plan_duration_changed.emit(k, v))
            card.preview_clicked.connect(lambda k=kind: self.preview_requested.emit(k))

    @staticmethod
    def _preset_tooltip(key: str) -> str:
        tips = {
            "office": "办公久坐推荐：远眺 20 分钟 / 20 秒，休息 40 分钟 / 5 分钟，起身 30 分钟 / 2 分钟。",
            "study": "备考学习：远眺 20 分钟 / 20 秒，休息 30 分钟 / 10 分钟（对应儿童青少年学习用屏建议），"
                     "起身 45 分钟 / 3 分钟。",
            "light": "专注优先：远眺 30 分钟 / 20 秒，休息 60 分钟 / 5 分钟，起身 60 分钟 / 2 分钟。",
        }
        return tips.get(key, "")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow(self.width())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._reflow(self.width())

    def _reflow(self, width: float) -> None:
        cols = 3 if width >= 980 else (2 if width >= 760 else 1)
        if cols == self._cols:
            return
        self._cols = cols
        for card in self.cards.values():
            self.cards_grid.removeWidget(card)
        for i in range(3):
            self.cards_grid.setColumnStretch(i, 0)
        for i, kind in enumerate(config.KINDS):
            # 两列时第三张卡横跨两列，避免第二行右侧留出缺口
            span = 2 if (cols == 2 and i == 2) else 1
            self.cards_grid.addWidget(self.cards[kind], i // cols, i % cols, 1, span)
        for i in range(cols):
            self.cards_grid.setColumnStretch(i, 1)

    def set_state(self, plan: dict) -> None:
        all_off = True
        for kind, card in self.cards.items():
            cfg = plan[kind]
            card.set_values(cfg["interval_min"], cfg["duration_sec"])
            card.set_enabled_state(bool(cfg["enabled"]))
            if cfg["enabled"]:
                all_off = False
        self.preview_card.set_plan(plan)
        matched = config.match_preset(plan)
        for key, chip in self.preset_chips.items():
            chip.blockSignals(True)
            chip.setChecked(key == matched)
            chip.blockSignals(False)
        self.custom_label.setVisible(matched is None)
        if all_off:
            self.banner.show_message("所有提醒均已关闭。你仍可以预览引导，或随时在下方重新开启任意一档。")
        else:
            self.banner.setVisible(False)


# ---------------------------------------------------------------------------
# 数据与节律页
# ---------------------------------------------------------------------------
