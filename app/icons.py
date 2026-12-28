"""矢量图标集（SVG，统一 24 网格、圆角线帽）。

界面图标全部来自本模块，不使用 emoji 或位图，保证 4K 下依然锐利。
"""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_ICON_BODIES = {
    "dashboard": (
        '<rect x="3.2" y="3.2" width="7.4" height="8.2" rx="2.2"/>'
        '<rect x="13.4" y="3.2" width="7.4" height="5" rx="2.2"/>'
        '<rect x="3.2" y="14.4" width="7.4" height="6.4" rx="2.2"/>'
        '<rect x="13.4" y="11.2" width="7.4" height="9.6" rx="2.2"/>'
    ),
    "eye": (
        '<path d="M2.6 12S6.1 5.7 12 5.7 21.4 12 21.4 12 17.9 18.3 12 18.3 2.6 12 2.6 12Z"/>'
        '<circle cx="12" cy="12" r="3"/>'
    ),
    "timer": (
        '<circle cx="12" cy="13.2" r="7.6"/><path d="M12 9.2v4.3l2.8 1.8"/>'
        '<path d="M9.2 2.6h5.6"/>'
    ),
    "chart": (
        '<path stroke-width="2.6" d="M5 20v-6.5"/><path stroke-width="2.6" d="M12 20V5"/>'
        '<path stroke-width="2.6" d="M19 20v-9.5"/><path opacity="0.45" d="M3 20.2h18"/>'
    ),
    "book": (
        '<path d="M3 5.6c3-1.1 6-1.1 9 0v14c-3-1.1-6-1.1-9 0v-14Z"/>'
        '<path d="M21 5.6c-3-1.1-6-1.1-9 0v14c3-1.1 6-1.1 9 0v-14Z"/>'
    ),
    "settings": (
        '<path d="M4 7h9.5"/><circle cx="16.6" cy="7" r="2.4"/>'
        '<path d="M20 17h-9.5"/><circle cx="7.4" cy="17" r="2.4"/>'
    ),
    "play": '<path d="M8.5 5.5v13l10.2-6.5L8.5 5.5Z" fill="{c}"/>',
    "pause": '<path stroke-width="2.6" d="M9 5.6v12.8"/><path stroke-width="2.6" d="M15 5.6v12.8"/>',
    "close": '<path d="M6.2 6.2l11.6 11.6M17.8 6.2L6.2 17.8"/>',
    "minimize": '<path d="M5.2 12h13.6"/>',
    "maximize": '<rect x="5.2" y="5.2" width="13.6" height="13.6" rx="2.6"/>',
    "restore": (
        '<rect x="4.8" y="8.4" width="10.8" height="10.8" rx="2.2"/>'
        '<path d="M8.6 5.4h7.4a2.6 2.6 0 0 1 2.6 2.6v7.4"/>'
    ),
    "check": '<path d="M5 12.6l4.4 4.4L19.2 6.8"/>',
    "chevron": '<path d="M9.2 5.2L16 12l-6.8 6.8"/>',
    "plus": '<path d="M12 5.2v13.6M5.2 12h13.6"/>',
    "minus": '<path d="M5.2 12h13.6"/>',
    "moon": '<path d="M20.4 14.4A8.6 8.6 0 1 1 9.6 3.6a6.9 6.9 0 0 0 10.8 10.8Z"/>',
    "sun": (
        '<circle cx="12" cy="12" r="4.1"/><path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2'
        'M5.4 5.4l1.5 1.5M17.1 17.1l1.5 1.5M18.6 5.4l-1.5 1.5M6.9 17.1l-1.5 1.5"/>'
    ),
    "monitor": (
        '<rect x="3" y="4.4" width="18" height="12.2" rx="2.6"/>'
        '<path d="M8.6 20h6.8M12 16.6V20"/>'
    ),
    "cup": (
        '<path d="M5 8.2h11.8v6a4.8 4.8 0 0 1-4.8 4.8h-2.2A4.8 4.8 0 0 1 5 14.2v-6Z"/>'
        '<path d="M16.8 9.6h1.4a2.5 2.5 0 0 1 0 5h-1.4"/><path d="M8.2 3.4v2M11.8 3.4v2"/>'
    ),
    "walk": (
        '<circle cx="13" cy="4.4" r="1.8"/>'
        '<path d="M10.6 21l1.4-5.4-2.4-2 1-4.8 2.9 1.9 2.8 1"/>'
        '<path d="M12.2 15.4l1.4-3.2"/><path d="M9.2 10.6L7.2 14l2.4 1.5"/>'
    ),
    "leaf": (
        '<path d="M20 4.2C10.2 4.2 4.2 9 4.2 16c0 1.9.9 2.9.9 2.9s6.8.1 10.6-3.8c2.5-2.6 4.3-7.1 4.3-10.9Z"/>'
        '<path d="M4.6 20c3-6.2 7.1-9.1 12.2-12.3"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="8.8"/><path d="M12 11v5.2"/><path d="M12 7.6v.2"/>'
    ),
    "shield": (
        '<path d="M12 3.2l7.4 2.9v5.5c0 4.4-2.9 7.8-7.4 9.4-4.5-1.6-7.4-5-7.4-9.4V6.1L12 3.2Z"/>'
        '<path d="M8.8 12l2.2 2.2 4.2-4.4"/>'
    ),
    "arrow_up_right": '<path d="M7 17L17 7M9.2 7H17v7.8"/>',
    "volume": (
        '<path d="M4 9.4v5.2h3.4L12 18.4V5.6L7.4 9.4H4Z"/>'
        '<path d="M15.4 9.2a4 4 0 0 1 0 5.6"/><path d="M18 6.6a8 8 0 0 1 0 10.8"/>'
    ),
    "spark": (
        '<path d="M12 3.2l1.8 5.3 5.3 1.8-5.3 1.8L12 17.4l-1.8-5.3-5.3-1.8 5.3-1.8L12 3.2Z"/>'
    ),
    "refresh": (
        '<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path d="M20 4.2v4.6h-4.6"/>'
    ),
    "folder": (
        '<path d="M3 7.2A2.2 2.2 0 0 1 5.2 5h3.6l2 2.4h8A2.2 2.2 0 0 1 21 9.6v7.2a2.2 2.2 0 0 1-2.2 2.2H5.2'
        'A2.2 2.2 0 0 1 3 16.8V7.2Z"/>'
    ),
    "bell": (
        '<path d="M6.2 16v-5a5.8 5.8 0 0 1 11.6 0v5l1.6 2.1H4.6L6.2 16Z"/>'
        '<path d="M10 20.2a2 2 0 0 0 4 0"/>'
    ),
    "clock": '<circle cx="12" cy="12" r="8.6"/><path d="M12 7.4V12l3.2 2"/>',
    "apple": (
        '<path d="M12 7.8c-1.5-2.4-5.6-2.1-6.6 1.8-1 4 1.8 9.4 4.4 9.4 1 0 1.5-.6 2.2-.6s1.2.6 2.2.6c2.6 0 5.4-5.4 4.4-9.4-1-3.9-5.1-4.2-6.6-1.8Z"/>'
        '<path d="M12 7.8c0-2.2 1.5-3.8 3.6-4.2"/>'
    ),
}


def svg_text(name: str, color: str, stroke: float = 1.7) -> str:
    body = _ICON_BODIES[name].replace("{c}", color)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" '
        f'fill="none" stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}</svg>'
    )


@lru_cache(maxsize=512)
def _renderer(name: str, color: str, stroke: float) -> QSvgRenderer:
    return QSvgRenderer(QByteArray(svg_text(name, color, stroke).encode("utf-8")))


def draw_icon(painter: QPainter, name: str, rect: QRectF, color: str, stroke: float = 1.7) -> None:
    """在给定 QRectF 内绘制图标（矢量）。"""
    if name not in _ICON_BODIES:
        return
    _renderer(name, color, float(stroke)).render(painter, rect)


def render_pixmap(name: str, color: str, size: int, dpr: float = 1.0, stroke: float = 1.7) -> QPixmap:
    px = QPixmap(int(round(size * dpr)), int(round(size * dpr)))
    px.fill(Qt.GlobalColor.transparent)
    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_icon(painter, name, QRectF(0, 0, size * dpr, size * dpr), color, stroke)
    painter.end()
    px.setDevicePixelRatio(dpr)
    return px


def make_icon(name: str, color: str, size: int = 20, stroke: float = 1.7) -> QIcon:
    icon = QIcon()
    for dpr in (1.0, 1.25, 1.5, 2.0, 3.0):
        icon.addPixmap(render_pixmap(name, color, size, dpr, stroke))
    return icon


def app_icon() -> QIcon:
    """应用图标：松绿圆角方块 + 奶油色眼眶 + 琥珀色瞳仁。"""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        px = QPixmap(size, size)
        px.fill(Qt.GlobalColor.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QPen
        from PySide6.QtCore import QPointF

        s = size / 64.0
        p.scale(s, s)
        grad = QLinearGradient(0, 0, 64, 64)
        grad.setColorAt(0.0, QColor("#246657"))
        grad.setColorAt(1.0, QColor("#123A32"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(2, 2, 60, 60, 16, 16)
        eye = QPainterPath()
        eye.moveTo(13, 33)
        eye.quadTo(32, 13, 51, 33)
        eye.quadTo(32, 51, 13, 33)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#F7F2E7"), 3.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(eye)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#E8A23A"))
        p.drawEllipse(QPointF(32, 32.5), 8.6, 8.6)
        p.setBrush(QColor("#153F36"))
        p.drawEllipse(QPointF(32, 32.5), 3.5, 3.5)
        p.setBrush(QColor("#FBF0DC"))
        p.drawEllipse(QPointF(35.2, 29.4), 1.7, 1.7)
        p.end()
        icon.addPixmap(px)
    return icon
