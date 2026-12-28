"""全屏休息引导窗口（远眺 / 休息 / 起身活动 的视觉与交互；由 app/overlay.py 拆分）。"""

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
# 休息引导视觉参数
# ---------------------------------------------------------------------------
_GUIDE_CONTENT: Dict[str, Dict[str, Any]] = {
    "eye": {
        "kicker": "20-20-20 · 远眺时间",
        "title": "把目光，放到 6 米之外",
        "subtitle": "望向窗外最远的树或天空，让眼睛从近距离聚焦里松开",
        "chips": ["望向 6 米外", "缓慢眨眼 5 次", "放松肩颈"],
        "hint": "目标：≥ 20 秒 · 距离：约 6 米（20 英尺）",
    },
    "rest": {
        "kicker": "深度休息 · 离开屏幕",
        "title": "合上眼，歇一会儿",
        "subtitle": "闭目或远眺，放松肩膀与后颈；让眼睛和大脑都停一下",
        "chips": ["闭眼 30 秒", "起身走两步", "喝口水"],
        "hint": "休息结束后，三档提醒会重新开始计时",
    },
    "move": {
        "kicker": "起身活动 · 打断久坐",
        "title": "站起来，走两步",
        "subtitle": "离开座位，接杯水或走到窗边；顺便看看远处",
        "chips": ["走到窗边", "肩颈绕环 5 次", "接一杯水"],
        "hint": "每坐 30 分钟，起身活动 1–3 分钟",
    },
}

_FIREFLIES = [(random.Random(11 + i).random(), random.Random(29 + i).random(),
               random.Random(47 + i).random(), random.Random(71 + i).random())
              for i in range(10)]


class GuideWindow(QWidget):
    """单屏休息引导窗口（背景 + 文案 + 倒计时环 + 可选按钮）。"""

    def __init__(self, screen: QScreen, interactive: bool = True):
        super().__init__(None)
        self._screen = screen
        self.interactive = interactive
        self.state: Dict[str, Any] = {
            "kind": "eye", "title": "", "subtitle": "", "kicker": "", "chips": [],
            "hint": "", "remaining": 0.0, "duration": 20.0, "phase": 0.0,
            "reduce_motion": False, "preview": False, "primary": interactive,
        }
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        if not interactive:
            flags |= Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, not interactive)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus if interactive else Qt.FocusPolicy.NoFocus)
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.btn_done: Optional[QPushButton] = None
        self.btn_snooze: Optional[QPushButton] = None
        self.btn_skip: Optional[QPushButton] = None
        self.on_done = None
        self.on_snooze = None
        self.on_skip = None
        if interactive:
            self._build_buttons()
        self.setAccessibleName("护眼休息引导")

    def _build_buttons(self) -> None:
        self.btn_done = QPushButton("我休息好了", self)
        self.btn_done.setProperty("variant", "guidePrimary")
        self.btn_done.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_done.setFixedHeight(46)
        self.btn_done.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.btn_snooze = QPushButton(f"稍后 {SNOOZE_SEC // 60} 分钟", self)
        self.btn_snooze.setProperty("variant", "guideGhost")
        self.btn_snooze.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_snooze.setFixedHeight(46)
        self.btn_snooze.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.btn_skip = QPushButton("跳过本次", self)
        self.btn_skip.setProperty("variant", "guideGhost")
        self.btn_skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_skip.setFixedHeight(46)
        self.btn_skip.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.btn_done.clicked.connect(lambda: self.on_done and self.on_done())
        self.btn_snooze.clicked.connect(lambda: self.on_snooze and self.on_snooze())
        self.btn_skip.clicked.connect(lambda: self.on_skip and self.on_skip())
        for button in (self.btn_done, self.btn_snooze, self.btn_skip):
            button.installEventFilter(self)
        # 初始焦点留在窗口本身，避免误按 Enter 直接完成
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def sync_state(self, state: Dict[str, Any]) -> None:
        self.state = state
        if self.btn_done is not None:
            self.btn_done.setEnabled(bool(state.get("done_enabled", False)))
        self.update()

    def eventFilter(self, obj, event) -> bool:
        """让 Enter 在聚焦按钮时也生效（Space 由 QPushButton 原生处理）。"""
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if obj is self.btn_done:
                if self.btn_done.isEnabled() and self.on_done:
                    self.on_done()
                return True
            if obj is self.btn_snooze:
                if self.on_snooze:
                    self.on_snooze()
                return True
            if obj is self.btn_skip:
                if self.on_skip:
                    self.on_skip()
                return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.btn_done is None:
            return
        widths = (132, 150, 122)
        gap = 12
        total = sum(widths) + gap * 2
        x = int((self.width() - total) / 2)
        y = int(self.height() - 64 - 46)
        self.btn_snooze.setGeometry(x, y, widths[0], 46)
        self.btn_done.setGeometry(x + widths[0] + gap, y, widths[1], 46)
        self.btn_skip.setGeometry(x + widths[0] + widths[1] + gap * 2, y, widths[2], 46)

    def keyPressEvent(self, event) -> None:
        if not self.interactive:
            event.ignore()
            return
        if event.key() == Qt.Key.Key_Escape:
            if self.on_skip:
                self.on_skip()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            # 焦点在按钮上时交给按钮自己处理
            if self.focusWidget() is not None:
                super().keyPressEvent(event)
                return
            if self.btn_done is not None and self.btn_done.isEnabled() and self.on_done:
                self.on_done()
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------
    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        w, h = float(self.width()), float(self.height())
        s = max(0.62, min(1.75, min(w / 1920.0, h / 1080.0)))
        state = self.state
        kind = state.get("kind", "eye")
        phase = float(state.get("phase", 0.0))
        reduce_motion = bool(state.get("reduce_motion", False))

        self._paint_background(painter, w, h, s, phase, reduce_motion)
        self._paint_content(painter, w, h, s, kind, state)

        if not self.interactive:
            # 副屏只显示背景与文案；在底部放一行小字
            painter.setFont(make_font(12, 500))
            painter.setPen(qcolor("hero_dim"))
            painter.drawText(QRectF(0, h - 44, w, 20),
                             Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
                             "清眸 · 请休息一下")

    def _paint_background(self, painter: QPainter, w: float, h: float, s: float,
                          phase: float, reduce_motion: bool) -> None:
        # 底色渐变
        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0.0, QColor("#0A2620"))
        bg.setColorAt(0.46, QColor("#15473B"))
        bg.setColorAt(1.0, QColor("#0C2E27"))
        painter.fillRect(QRectF(0, 0, w, h), bg)

        # 暖色光晕（右上）
        cx, cy = w * 0.80, h * 0.24
        glow_r = max(w, h) * 0.55
        glow = QRadialGradient(QPointF(cx, cy), glow_r)
        breathe = 0.0 if reduce_motion else math.sin(phase * 0.5) * 0.025
        glow.setColorAt(0.0, QColor(245, 193, 108, int(78 + breathe * 400)))
        glow.setColorAt(0.32, QColor(232, 162, 58, 34))
        glow.setColorAt(1.0, QColor(232, 162, 58, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(cx, cy), glow_r, glow_r)

        # 太阳 / 月亮
        orb_r = 92.0 * s
        orb = QRadialGradient(QPointF(cx - orb_r * 0.25, cy - orb_r * 0.3), orb_r * 1.6)
        orb.setColorAt(0.0, QColor("#FCE3B5"))
        orb.setColorAt(0.45, QColor("#F4C377"))
        orb.setColorAt(1.0, QColor("#E2943C"))
        painter.setBrush(orb)
        painter.drawEllipse(QPointF(cx, cy), orb_r, orb_r)

        # 星点
        for i, (fx, fy, fr, fs) in enumerate(_FIREFLIES):
            px = fx * w * 0.92 + w * 0.03
            py = fy * h * 0.56 + h * 0.03
            if not reduce_motion:
                py += math.sin(phase * 0.22 + i * 1.7) * 14.0 * s
                px += math.cos(phase * 0.18 + i * 0.9) * 10.0 * s
            twinkle = 0.35 + 0.35 * (0.5 + 0.5 * math.sin(phase * 0.6 + i * 2.1))
            alpha = int(255 * (0.18 + 0.55 * fs) * (1.0 if reduce_motion else twinkle))
            painter.setBrush(QColor(247, 230, 190, alpha))
            painter.drawEllipse(QPointF(px, py), (1.2 + fr * 1.8) * s, (1.2 + fr * 1.8) * s)

        # 三层远山（越靠前越深）
        self._paint_hills(painter, w, h, s)

    def _paint_hills(self, painter: QPainter, w: float, h: float, s: float) -> None:
        layers = [
            (0.735, 0.085, QColor(27, 79, 67, 170), 0.9, 1.4),
            (0.795, 0.075, QColor(19, 61, 52, 210), 1.7, 2.2),
            (0.865, 0.060, QColor(12, 43, 36, 238), 2.7, 3.1),
        ]
        for base_frac, amp_frac, color, f1, f2 in layers:
            path = QPainterPath()
            base_y = h * base_frac
            amp = h * amp_frac
            path.moveTo(-10, h + 10)
            path.lineTo(-10, base_y)
            steps = 24
            for i in range(steps + 1):
                x = -10 + (w + 20) * i / steps
                t = i / steps
                y = base_y - amp * (0.55 + 0.45 * math.sin(t * math.pi * f1 + 0.6)) \
                    - amp * 0.22 * math.sin(t * math.pi * f2 * 2.2 + 1.3)
                path.lineTo(x, y)
            path.lineTo(w + 10, h + 10)
            path.closeSubpath()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawPath(path)

    def _paint_content(self, painter: QPainter, w: float, h: float, s: float,
                       kind: str, state: Dict[str, Any]) -> None:
        content = _GUIDE_CONTENT.get(kind, _GUIDE_CONTENT["eye"])
        center_x = w / 2.0

        # Kicker 胶囊
        kicker = str(state.get("kicker", content["kicker"]))
        k_font = make_font(max(12, int(15 * s)), 700)
        fm = QFontMetrics(k_font)
        kw = fm.horizontalAdvance(kicker) + 34 * s
        kh = 30 * s
        k_rect = QRectF(center_x - kw / 2, h * 0.105, kw, kh)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(245, 193, 108, 30))
        painter.drawRoundedRect(k_rect, kh / 2, kh / 2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(245, 193, 108, 95), 1.0))
        painter.drawRoundedRect(k_rect, kh / 2, kh / 2)
        painter.setFont(k_font)
        painter.setPen(QColor("#F5C16C"))
        painter.drawText(k_rect, Qt.AlignmentFlag.AlignCenter, kicker)

        # 标题
        title = str(state.get("title", content["title"]))
        title_size = max(26, min(84, int(50 * s)))
        title_font = make_font(title_size, 700)
        fm = QFontMetrics(title_font)
        while fm.horizontalAdvance(title) > w * 0.90 and title_size > 24:
            title_size -= 2
            title_font = make_font(title_size, 700)
            fm = QFontMetrics(title_font)
        painter.setFont(title_font)
        painter.setPen(qcolor("ink_inverse"))
        painter.drawText(QRectF(w * 0.05, h * 0.155, w * 0.90, title_size * 1.5),
                         Qt.AlignmentFlag.AlignCenter, title)

        # 副标题
        subtitle = str(state.get("subtitle", content["subtitle"]))
        sub_size = max(14, min(26, int(19 * s)))
        sub_font = make_font(sub_size, 500)
        fm = QFontMetrics(sub_font)
        while fm.horizontalAdvance(subtitle) > w * 0.86 and sub_size > 13:
            sub_size -= 1
            sub_font = make_font(sub_size, 500)
        painter.setFont(sub_font)
        painter.setPen(QColor("#C9DCD4"))
        painter.drawText(QRectF(w * 0.07, h * 0.155 + title_size * 1.55, w * 0.86, sub_size * 1.9),
                         Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, subtitle)

        # 倒计时环
        ring_d = max(176.0, min(420.0, 268.0 * s))
        ring_cy = h * 0.515
        self._paint_ring(painter, center_x, ring_cy, ring_d, s, state)

        # 提示语
        hint = str(state.get("hint", content["hint"]))
        hint_y = ring_cy + ring_d / 2.0 + 20 * s
        painter.setFont(make_font(max(12, int(14 * s)), 500))
        painter.setPen(QColor("#B7CEC5"))
        painter.drawText(QRectF(w * 0.08, hint_y, w * 0.84, 26 * s),
                         Qt.AlignmentFlag.AlignCenter, hint)

        # 建议胶囊
        chips = list(state.get("chips", content["chips"]))
        chip_font = make_font(max(12, int(14 * s)), 600)
        fm = QFontMetrics(chip_font)
        chip_h = 34 * s
        chip_gap = 12 * s
        widths = [fm.horizontalAdvance(c) + 34 * s for c in chips]
        total_w = sum(widths) + chip_gap * max(0, len(chips) - 1)
        chips_y = hint_y + 30 * s
        x = center_x - total_w / 2.0
        for c, cw in zip(chips, widths):
            rect = QRectF(x, chips_y, cw, chip_h)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(247, 242, 231, 20))
            painter.drawRoundedRect(rect, chip_h / 2, chip_h / 2)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(247, 242, 231, 44), 1.0))
            painter.drawRoundedRect(rect, chip_h / 2, chip_h / 2)
            painter.setFont(chip_font)
            painter.setPen(QColor("#DCE9E3"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, c)
            x += cw + chip_gap

        # 顶部品牌
        painter.setFont(make_font(max(11, int(12 * s)), 700))
        painter.setPen(QColor(247, 242, 231, 150))
        painter.drawText(QRectF(36 * s, 28 * s, 220 * s, 24 * s),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "清眸 CLEARGAZE")

        # 底部说明（按钮存在时放在按钮下方；否则放在底部）
        if self.interactive:
            painter.setFont(make_font(11, 500))
            painter.setPen(QColor(247, 242, 231, 170))
            painter.drawText(QRectF(0, h - 30, w, 18), Qt.AlignmentFlag.AlignCenter,
                             "Esc 跳过 · Tab 切换按钮 · Enter 确认")
        else:
            painter.setFont(make_font(11, 500))
            painter.setPen(QColor(247, 242, 231, 170))
            painter.drawText(QRectF(0, h - 30, w, 18), Qt.AlignmentFlag.AlignCenter,
                             "清眸 · 请休息一下")

    def _paint_ring(self, painter: QPainter, cx: float, cy: float, d: float,
                    s: float, state: Dict[str, Any]) -> None:
        remaining = max(0.0, float(state.get("remaining", 0.0)))
        duration = max(1.0, float(state.get("duration", 1.0)))
        ratio = max(0.0, min(1.0, remaining / duration))
        thickness = max(8.0, 13.0 * s)
        inset = thickness / 2.0 + 4.0
        rect = QRectF(cx - d / 2.0 + inset, cy - d / 2.0 + inset, d - 2 * inset, d - 2 * inset)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(247, 242, 231, 26), thickness, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap))
        painter.drawArc(rect, 0, 360 * 16)
        if ratio > 0.001:
            grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
            grad.setColorAt(0.0, QColor("#F5C16C"))
            grad.setColorAt(1.0, QColor("#E8A23A"))
            painter.setPen(QPen(grad, thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawArc(rect, 90 * 16, int(-360 * 16 * ratio))

        # 中央数字
        if duration >= 60:
            num_text = fmt_clock(remaining)
            num_size = max(40, min(104, int(76 * s)))
        else:
            num_text = str(max(0, int(math.ceil(remaining - 1e-6))))
            num_size = max(56, min(150, int(112 * s)))
        num_font = make_font(num_size, 700, numeric=True)
        fm = QFontMetrics(num_font)
        num_h = fm.height()
        painter.setFont(num_font)
        painter.setPen(qcolor("ink_inverse"))
        painter.drawText(QRectF(cx - d * 0.42, cy - num_h * 0.56, d * 0.84, num_h),
                         Qt.AlignmentFlag.AlignCenter, num_text)

        unit_text = "剩余时间" if duration >= 60 else "秒 · 慢慢来"
        painter.setFont(make_font(max(12, int(15 * s)), 500))
        painter.setPen(QColor("#C9DCD4"))
        painter.drawText(QRectF(cx - d * 0.4, cy + num_h * 0.44, d * 0.8, 24 * s),
                         Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, unit_text)
