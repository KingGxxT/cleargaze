"""清眸页面：护眼科普 Learn（由 app/pages.py 拆分；共享基类见 page_base.py）。"""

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


_EVIDENCE_CARDS = [
    {
        "icon": "eye", "fg": "pine", "bg": "pine_soft", "tag": "共识 · 证据强", "tag_color": "pine",
        "title": "20-20-20 法则",
        "body": "每近距离用眼 20 分钟，抬头眺望 6 米（20 英尺）外至少 20 秒。多机构一致推荐，"
                "是成本最低、最值得先养成的护眼习惯。",
        "source": "来源：AOA · AAO · Mayo Clinic · 国家卫健委科普",
    },
    {
        "icon": "shield", "fg": "pine", "bg": "pine_soft", "tag": "证据强 · 反直觉", "tag_color": "pine",
        "title": "视疲劳的真凶，不是蓝光",
        "body": "长时间盯屏时眨眼减少、持续近距离聚焦、眩光与干眼才是主因。AAO 不推荐专门用于电脑的"
                "防蓝光眼镜；Cochrane 2023 纳入 17 项 RCT，也未发现蓝光过滤镜片能短期减轻视疲劳。",
        "source": "来源：AAO · Cochrane 2023 · Cleveland Clinic",
    },
    {
        "icon": "moon", "fg": "amber_deep", "bg": "amber_soft", "tag": "证据有限 · 别夸大", "tag_color": "amber",
        "title": "护眼模式能帮什么",
        "body": "软件暖色遮罩降低色温，傍晚使用可减少短波蓝光暴露，可能有助于睡前放松；但它不能预防或"
                "治疗近视，也不能替代休息。睡前 2–3 小时尽量少看屏幕。",
        "source": "来源：AAO · Cochrane 2023 · 国内科普媒体",
    },
    {
        "icon": "monitor", "fg": "pine", "bg": "pine_soft", "tag": "多机构建议", "tag_color": "pine",
        "title": "屏幕怎么摆",
        "body": "距离约一臂（≥50 cm，约 50–63 cm）；屏幕上沿与眼平齐或略低，视线自然向下 10–15°；"
                "避开窗光与顶灯直射，屏幕亮度与环境相称，有反光时用防眩罩。",
        "source": "来源：AAO · Mayo Clinic · 国家卫健委《近视防治指南（2024 年版）》",
    },
    {
        "icon": "walk", "fg": "coral_deep", "bg": "coral_soft", "tag": "证据强 · 久坐研究", "tag_color": "pine",
        "title": "起身，比你想的更重要",
        "body": "长时间静坐与心血管、代谢等多种健康风险相关。每 30 分钟起身 1–3 分钟，或至少每小时"
                "走动一次；接水、走到窗边、站着打电话都算。",
        "source": "来源：Mayo Clinic · ACP · Cleveland Clinic",
    },
    {
        "icon": "info", "fg": "ink_2", "bg": "surface_sunk", "tag": "安全边界", "tag_color": "amber",
        "title": "什么时候该看眼科",
        "body": "多数屏幕相关眼不适是暂时性的。若眼痛、持续头痛、视力改变，或干涩在休息与人工泪液后"
                "仍不缓解，请及时就医。本程序不提供诊断或治疗。",
        "source": "来源：AAO · Mayo Clinic",
    },
]

_SOURCES = [
    ("S1", "AOA · Computer Vision Syndrome"),
    ("S2", "AAO · Are Blue Light-Blocking Glasses Worth It?"),
    ("S3", "Mayo Clinic · Eyestrain — Diagnosis and treatment"),
    ("S4", "Mayo Clinic · Avoiding pain while working at a desk"),
    ("S6", "Mayo Clinic · How staring at screens can affect your vision"),
    ("S7", "Cochrane 2023 · Blue-light filtering spectacle lenses"),
    ("S8", "Cleveland Clinic · Do Blue Light Glasses Work?"),
    ("S9", "Cleveland Clinic · Health effects of poor posture"),
    ("S10", "国家卫健委 ·《近视防治指南（2024 年版）》"),
    ("S11", "全国综合防控近视宣讲团 · 儿童青少年近视防控三十问答（2024）"),
]


class EvidenceCard(QFrame):
    def __init__(self, data: dict, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(IconChip(data["icon"], data["fg"], data["bg"], 32, 17, 10))
        top.addWidget(make_label(data["title"], size=15, weight=700, color="ink"))
        top.addStretch(1)
        tag = QLabel(data["tag"])
        if data.get("tag_color") == "amber":
            tag.setStyleSheet("background: #FBF0DC; color: #94570A; border-radius: 10px; "
                              "padding: 3px 9px; font-size: 11px; font-weight: 700;")
        else:
            tag.setStyleSheet("background: #E4EFEA; color: #1D5A4C; border-radius: 10px; "
                              "padding: 3px 9px; font-size: 11px; font-weight: 700;")
        top.addWidget(tag)
        root.addLayout(top)
        body = make_label(data["body"], size=12, color="ink_2", wrap=True)
        root.addWidget(body)
        root.addStretch(1)
        root.addWidget(make_label(data["source"], obj="micro", wrap=True))


class LearnPage(Page):
    eye_clicked = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._wide: Optional[bool] = None
        header, self.title_label, self.sub_label = page_header(
            "护眼科普", "每一条建议，都有出处。我们把证据和「不能做什么」都写清楚。"
        )
        self.btn_eye = make_button("立即远眺", "primary", "eye", height=38)
        self.btn_eye.clicked.connect(self.eye_clicked.emit)
        header.addWidget(self.btn_eye, 0, Qt.AlignmentFlag.AlignVCenter)
        self.body.addLayout(header)

        # 三件事
        summary = QFrame()
        summary.setObjectName("tintPine")
        sl = QVBoxLayout(summary)
        sl.setContentsMargins(18, 12, 18, 14)
        sl.setSpacing(8)
        sl.addWidget(make_label("先记住三件事", size=11, weight=700, color="pine"))
        self.summary_wrap = QWidget()
        self.summary_grid = QGridLayout(self.summary_wrap)
        self.summary_grid.setContentsMargins(0, 0, 0, 0)
        self.summary_grid.setHorizontalSpacing(18)
        self.summary_grid.setVerticalSpacing(10)
        self.summary_blocks = []
        items = [
            ("1", "每 20 分钟，远眺 20 秒", "望向 6 米外，让眼睛从近距离聚焦里松开。"),
            ("2", "蓝光过滤不能防近视", "它只在傍晚帮助减少短波光暴露，别把它当护眼主力。"),
            ("3", "每 30 分钟，起身动一动", "打断久坐，接水、走到窗边都算。"),
        ]
        for num, title, sub in items:
            block = QWidget()
            bl = QHBoxLayout(block)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(10)
            badge = QLabel(num)
            badge.setFixedSize(26, 26)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setStyleSheet("background: #1D5A4C; color: #F7F2E7; border-radius: 13px; "
                                "font-size: 12px; font-weight: 700;")
            bl.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
            col = QVBoxLayout()
            col.setSpacing(1)
            col.addWidget(make_label(title, size=14, weight=700, color="ink"))
            col.addWidget(make_label(sub, size=12, color="ink_2", wrap=True))
            bl.addLayout(col, 1)
            self.summary_blocks.append(block)
        sl.addWidget(self.summary_wrap)
        self.body.addWidget(summary)

        # 证据卡
        self.ev_wrap = QWidget()
        self.ev_grid = QGridLayout(self.ev_wrap)
        self.ev_grid.setContentsMargins(0, 0, 0, 0)
        self.ev_grid.setSpacing(14)
        self.ev_cards = [EvidenceCard(d) for d in _EVIDENCE_CARDS]
        self.body.addWidget(self.ev_wrap)

        # 来源卡
        src_card = QFrame()
        src_card.setObjectName("card")
        scl = QVBoxLayout(src_card)
        scl.setContentsMargins(20, 14, 20, 16)
        scl.setSpacing(8)
        s_top = QHBoxLayout()
        s_top.addWidget(make_label("参考来源", obj="cardTitle"))
        s_top.addStretch(1)
        s_top.addWidget(make_label("检索日期 2026-12-28 · 完整要点见调研报告", obj="caption"))
        scl.addLayout(s_top)
        self.src_wrap = QWidget()
        self.src_grid = QGridLayout(self.src_wrap)
        self.src_grid.setContentsMargins(0, 0, 0, 0)
        self.src_grid.setHorizontalSpacing(18)
        self.src_grid.setVerticalSpacing(4)
        for idx, (sid, text) in enumerate(_SOURCES):
            lbl = make_label(f"{sid}  {text}", size=12, color="ink_2", wrap=True)
            self.src_grid.addWidget(lbl, idx // 2, idx % 2)
        scl.addWidget(self.src_wrap)
        self.body.addWidget(src_card)

        # 边界声明
        disclaimer = QFrame()
        disclaimer.setObjectName("cardSoft")
        dl = QHBoxLayout(disclaimer)
        dl.setContentsMargins(16, 10, 16, 10)
        dl.setSpacing(8)
        dl.addWidget(IconWidget("shield", "ink_3", 16), 0, Qt.AlignmentFlag.AlignTop)
        dl.addWidget(make_label(
            "清眸是健康习惯辅助工具，不是医疗器械，不构成医疗建议。若持续眼痛、头痛或视力变化，请及时就医。",
            size=12, color="ink_2", wrap=True,
        ), 1)
        self.body.addWidget(disclaimer)
        self.body.addStretch(1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow(self.width())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._reflow(self.width())

    def _reflow(self, width: float) -> None:
        wide = width >= 900
        if wide == self._wide:
            return
        self._wide = wide
        for block in self.summary_blocks:
            self.summary_grid.removeWidget(block)
        for card in self.ev_cards:
            self.ev_grid.removeWidget(card)
        while self.src_grid.count():
            item = self.src_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        for i in range(3):
            self.summary_grid.setColumnStretch(i, 0)
        for i in range(2):
            self.ev_grid.setColumnStretch(i, 0)
        for idx, (sid, text) in enumerate(_SOURCES):
            lbl = make_label(f"{sid}  {text}", size=12, color="ink_2", wrap=True)
            if wide:
                self.src_grid.addWidget(lbl, idx // 2, idx % 2)
            else:
                self.src_grid.addWidget(lbl, idx, 0)
        if wide:
            for i, block in enumerate(self.summary_blocks):
                self.summary_grid.addWidget(block, 0, i)
                self.summary_grid.setColumnStretch(i, 1)
            for i, card in enumerate(self.ev_cards):
                self.ev_grid.addWidget(card, i // 2, i % 2)
                self.ev_grid.setColumnStretch(i % 2, 1)
        else:
            for i, block in enumerate(self.summary_blocks):
                self.summary_grid.addWidget(block, i, 0)
            self.summary_grid.setColumnStretch(0, 1)
            for i, card in enumerate(self.ev_cards):
                self.ev_grid.addWidget(card, i, 0)
            self.ev_grid.setColumnStretch(0, 1)
