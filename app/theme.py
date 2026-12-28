"""视觉主题：字体帮助函数与全局 QSS。"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QApplication

from .config import FONT_FALLBACK, FONT_NUM, FONT_UI, PALETTE


def qcolor(name_or_hex: str, alpha: int | None = None) -> QColor:
    """支持 token 名或 #RRGGBB；alpha 0–255。"""
    value = PALETTE.get(name_or_hex, name_or_hex)
    color = QColor(value)
    if alpha is not None:
        color.setAlpha(max(0, min(255, int(alpha))))
    return color


def make_font(size: int, weight: int = 400, numeric: bool = False, italic: bool = False) -> QFont:
    family = FONT_NUM if numeric else FONT_UI
    font = QFont(family)
    font.setPixelSize(int(size))
    font.setWeight(QFont.Weight(int(weight)))
    font.setItalic(italic)
    if numeric:
        font.setFamilies([FONT_NUM, FONT_FALLBACK, FONT_UI])
    else:
        font.setFamilies([FONT_UI, FONT_FALLBACK])
    return font


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    base = QFont(FONT_UI)
    base.setPixelSize(13)
    app.setFont(base)
    app.setStyleSheet(APP_QSS)


APP_QSS = f"""
QWidget {{{{
    color: {PALETTE['ink']};
    selection-background-color: {PALETTE['pine_soft']};
    selection-color: {PALETTE['ink']};
}}}}
QToolTip {{{{
    background: {PALETTE['pine_deep']};
    color: {PALETTE['ink_inverse']};
    border: 1px solid {PALETTE['pine']};
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}}}}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{{{
    width: 10px; background: transparent; margin: 4px 2px 4px 0;
}}}}
QScrollBar::handle:vertical {{{{
    background: #CFC7B9; border-radius: 3px; min-height: 36px;
}}}}
QScrollBar::handle:vertical:hover {{ background: #B7AD9C; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 0; }}

QLabel {{ background: transparent; }}
QLabel#h1 {{ font-size: 24px; font-weight: 700; color: {PALETTE['ink']}; }}
QLabel#sub {{ font-size: 13px; color: {PALETTE['ink_2']}; }}
QLabel#cardTitle {{ font-size: 15px; font-weight: 700; color: {PALETTE['ink']}; }}
QLabel#cardSub {{ font-size: 12px; color: {PALETTE['ink_3']}; }}
QLabel#caption {{ font-size: 12px; color: {PALETTE['ink_3']}; }}
QLabel#micro {{ font-size: 11px; color: {PALETTE['ink_3']}; }}
QLabel#value {{ font-size: 25px; font-weight: 700; color: {PALETTE['ink']}; }}
QLabel#valueSmall {{ font-size: 20px; font-weight: 700; color: {PALETTE['ink']}; }}
QLabel#sectionLabel {{ font-size: 11px; font-weight: 700; color: {PALETTE['ink_3']}; letter-spacing: 1px; }}
QLabel#heroKicker {{ font-size: 13px; font-weight: 700; color: #F5C16C; }}
QLabel#heroCount {{ font-size: 58px; font-weight: 700; color: {PALETTE['ink_inverse']}; }}
QLabel#heroSub {{ font-size: 13px; color: {PALETTE['hero_dim']}; }}
QLabel#heroSmall {{ font-size: 12px; color: {PALETTE['hero_dim']}; }}
QLabel#navBrand {{ font-size: 21px; font-weight: 700; color: {PALETTE['ink_inverse']}; letter-spacing: 2px; }}
QLabel#navBrandSub {{ font-size: 10px; font-weight: 600; color: {PALETTE['nav_dim']}; letter-spacing: 1px; }}
QLabel#navFoot {{ font-size: 11px; color: {PALETTE['nav_dim']}; }}
QLabel#darkCardTitle {{ font-size: 16px; font-weight: 700; color: {PALETTE['ink_inverse']}; }}
QLabel#darkCardSub {{ font-size: 12px; color: {PALETTE['hero_dim']}; }}
QLabel#metricDark {{ font-size: 26px; font-weight: 700; color: {PALETTE['ink_inverse']}; }}
QLabel#link {{ font-size: 12px; font-weight: 700; color: {PALETTE['pine']}; }}
QLabel#errorText {{ font-size: 12px; color: {PALETTE['coral_deep']}; }}

QFrame#card {{{{
    background: {PALETTE['surface']};
    border: 1px solid {PALETTE['line']};
    border-radius: 20px;
}}}}
QFrame#cardSoft {{{{
    background: {PALETTE['surface_soft']};
    border: 1px solid {PALETTE['line_soft']};
    border-radius: 18px;
}}}}
QFrame#tintPine {{{{
    background: {PALETTE['pine_soft']};
    border: 1px solid {PALETTE['pine_line']};
    border-radius: 18px;
}}}}
QFrame#tintAmber {{{{
    background: {PALETTE['amber_soft']};
    border: 1px solid #F0DDBC;
    border-radius: 18px;
}}}}
QFrame#tintCoral {{{{
    background: {PALETTE['coral_soft']};
    border: 1px solid #EFCFC7;
    border-radius: 18px;
}}}}
QFrame#banner {{{{
    background: {PALETTE['amber_soft']};
    border: 1px solid #EED9B4;
    border-radius: 14px;
}}}}
QFrame#bannerError {{{{
    background: {PALETTE['coral_soft']};
    border: 1px solid #EAC7BE;
    border-radius: 14px;
}}}}
QFrame#heroShell {{{{
    background: {PALETTE['pine_deep']};
    border: 1px solid rgba(255,255,255,0.10);
    border-radius: 22px;
}}}}
QFrame#sideStatus {{{{
    background: rgba(247, 242, 231, 0.06);
    border: 1px solid rgba(247, 242, 231, 0.10);
    border-radius: 16px;
}}}}
QFrame#settingsPanel {{{{
    background: {PALETTE['surface']};
    border: 1px solid {PALETTE['line']};
    border-radius: 22px;
}}}}
QFrame#shell {{{{
    background: {PALETTE['canvas']};
    border: 1px solid #E3DCD0;
    border-radius: 26px;
}}}}
QFrame#sidebar {{{{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #18473B, stop:1 #10362F);
    border-top-left-radius: 26px;
    border-bottom-left-radius: 26px;
}}}}
QMenu {{{{
    background: {PALETTE['surface']};
    border: 1px solid {PALETTE['line']};
    border-radius: 12px;
    padding: 6px;
}}}}
QMenu::item {{{{
    padding: 7px 24px 7px 14px;
    border-radius: 8px;
    color: {PALETTE['ink']};
    font-size: 13px;
}}}}
QMenu::item:selected {{ background: {PALETTE['pine_soft']}; color: {PALETTE['pine']}; }}
QMenu::item:disabled {{ color: {PALETTE['ink_3']}; }}
QMenu::separator {{ height: 1px; background: {PALETTE['line_soft']}; margin: 5px 8px; }}
QFrame#divider {{ background: {PALETTE['line_soft']}; border: none; max-height: 1px; min-height: 1px; }}
QFrame#segRow {{{{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
}}}}
QFrame#segRow[active="true"] {{{{
    background: #FBF4E8;
    border: 1px solid #F0DDBC;
}}}}

QPushButton {{{{
    border: 1px solid transparent;
    border-radius: 11px;
    padding: 0 14px;
    background: transparent;
    color: {PALETTE['ink']};
    font-family: "{FONT_UI}";
    font-size: 13px;
}}}}
QPushButton:focus {{ border: 2px solid {PALETTE['amber_deep']}; }}
QPushButton[variant="primary"] {{{{
    background: {PALETTE['pine']};
    color: {PALETTE['ink_inverse']};
    border: 1px solid {PALETTE['pine']};
    font-weight: 700;
}}}}
QPushButton[variant="primary"]:hover {{ background: #17493E; border-color: #17493E; }}
QPushButton[variant="primary"]:pressed {{ background: {PALETTE['pine_deep']}; }}
QPushButton[variant="primary"]:focus {{ border: 2px solid {PALETTE['amber']}; }}
QPushButton[variant="primary"]:disabled {{ background: #A9BEB6; border-color: #A9BEB6; color: #F7F2E7; }}

QPushButton[variant="amber"] {{{{
    background: {PALETTE['amber']};
    color: {PALETTE['ink']};
    border: 1px solid {PALETTE['amber']};
    font-weight: 700;
}}}}
QPushButton[variant="amber"]:hover {{ background: #F0B254; border-color: #F0B254; }}
QPushButton[variant="amber"]:focus {{ border: 2px solid {PALETTE['pine_deep']}; }}

QPushButton[variant="ghost"] {{{{
    background: transparent;
    color: {PALETTE['ink_2']};
    border: 1px solid {PALETTE['line']};
}}}}
QPushButton[variant="ghost"]:hover {{ background: {PALETTE['surface_soft']}; color: {PALETTE['ink']}; border-color: #D3CABB; }}
QPushButton[variant="ghost"]:focus {{ border: 2px solid {PALETTE['amber_deep']}; }}
QPushButton[variant="ghost"]:disabled {{ color: #9AA69F; border-color: {PALETTE['line_soft']}; }}

QPushButton[variant="soft"] {{{{
    background: {PALETTE['pine_soft']};
    color: {PALETTE['pine']};
    border: 1px solid {PALETTE['pine_soft']};
    font-weight: 700;
}}}}
QPushButton[variant="soft"]:hover {{ background: #D8E8E1; border-color: {PALETTE['pine_line']}; }}
QPushButton[variant="soft"]:focus {{ border: 2px solid {PALETTE['pine']}; }}

QPushButton[variant="darkGhost"] {{{{
    background: rgba(247,242,231,0.06);
    color: {PALETTE['ink_inverse']};
    border: 1px solid rgba(247,242,231,0.22);
}}}}
QPushButton[variant="darkGhost"]:hover {{ background: rgba(247,242,231,0.13); }}
QPushButton[variant="darkGhost"]:focus {{ border: 2px solid #F5C16C; }}
QPushButton[variant="darkGhost"]:disabled {{ color: rgba(247,242,231,0.45); border-color: rgba(247,242,231,0.10); }}

QPushButton[variant="chip"] {{{{
    background: {PALETTE['surface']};
    color: {PALETTE['ink_2']};
    border: 1px solid {PALETTE['line']};
    border-radius: 15px;
    padding: 0 12px;
    font-size: 12px;
}}}}
QPushButton[variant="chip"]:hover {{ border-color: {PALETTE['pine_line']}; color: {PALETTE['pine']}; }}
QPushButton[variant="chip"]:checked {{{{
    background: {PALETTE['pine_soft']};
    color: {PALETTE['pine']};
    border: 1px solid {PALETTE['pine']};
    font-weight: 700;
}}}}
QPushButton[variant="chip"]:focus {{ border: 2px solid {PALETTE['amber_deep']}; }}
QPushButton[variant="chipCream"] {{{{
    background: rgba(247,242,231,0.08);
    color: {PALETTE['hero_dim']};
    border: 1px solid rgba(247,242,231,0.16);
    border-radius: 15px;
    padding: 0 12px;
    font-size: 12px;
}}}}
QPushButton[variant="chipCream"]:hover {{ background: rgba(247,242,231,0.16); color: {PALETTE['ink_inverse']}; }}
QPushButton[variant="chipCream"]:checked {{{{
    background: #F5C16C; color: {PALETTE['pine_deep']}; border-color: #F5C16C; font-weight: 700;
}}}}
QPushButton[variant="chipCream"]:focus {{ border: 2px solid #F7F2E7; }}
QPushButton[variant="linkBtn"] {{{{
    background: transparent; border: 1px solid transparent; color: {PALETTE['pine']};
    font-weight: 700; padding: 0 4px;
}}}}
QPushButton[variant="linkBtn"]:hover {{ color: {PALETTE['pine_deep']}; }}
QPushButton[variant="linkBtn"]:focus {{ border: 2px solid {PALETTE['amber_deep']}; }}
QPushButton[variant="linkDark"] {{{{
    background: transparent; border: 1px solid transparent; color: #F5C16C;
    font-weight: 700; padding: 0 4px;
}}}}
QPushButton[variant="linkDark"]:hover {{ color: #FFD58C; }}
QPushButton[variant="linkDark"]:focus {{ border: 2px solid #F7F2E7; }}
QPushButton[variant="icon"] {{{{
    background: transparent; border: 1px solid transparent; border-radius: 10px; padding: 0;
}}}}
QPushButton[variant="icon"]:hover {{ background: rgba(30,42,38,0.07); }}
QPushButton[variant="icon"]:focus {{ border: 2px solid {PALETTE['amber_deep']}; }}
QPushButton[variant="win"] {{{{
    background: transparent; border: 1px solid transparent; border-radius: 9px; padding: 0;
}}}}
QPushButton[variant="win"]:hover {{ background: rgba(30,42,38,0.08); }}
QPushButton[variant="win"][danger="true"]:hover {{ background: {PALETTE['coral_soft']}; }}
QPushButton[variant="win"]:focus {{ border: 2px solid {PALETTE['amber_deep']}; }}
QPushButton[variant="step"] {{{{
    background: {PALETTE['surface_soft']};
    border: 1px solid {PALETTE['line']};
    border-radius: 10px;
    padding: 0;
}}}}
QPushButton[variant="step"]:hover {{ background: {PALETTE['pine_soft']}; border-color: {PALETTE['pine_line']}; }}
QPushButton[variant="step"]:focus {{ border: 2px solid {PALETTE['amber_deep']}; }}
QPushButton[variant="step"]:disabled {{ background: {PALETTE['surface_sunk']}; }}

QPushButton[variant="guidePrimary"] {{{{
    background: #F5C16C;
    color: {PALETTE['pine_deep']};
    border: 1px solid #F5C16C;
    border-radius: 23px;
    font-size: 14px;
    font-weight: 700;
    padding: 0 20px;
}}}}
QPushButton[variant="guidePrimary"]:hover {{ background: #FFD188; border-color: #FFD188; }}
QPushButton[variant="guidePrimary"]:focus {{ border: 2px solid #0A2820; }}
QPushButton[variant="guidePrimary"]:disabled {{{{
    background: rgba(247, 242, 231, 0.08);
    color: rgba(247, 242, 231, 0.38);
    border: 1px solid rgba(247, 242, 231, 0.12);
}}}}
QPushButton[variant="guideGhost"] {{{{
    background: rgba(247, 242, 231, 0.07);
    color: {PALETTE['ink_inverse']};
    border: 1px solid rgba(247, 242, 231, 0.26);
    border-radius: 23px;
    font-size: 14px;
    font-weight: 600;
    padding: 0 18px;
}}}}
QPushButton[variant="guideGhost"]:hover {{ background: rgba(247, 242, 231, 0.15); }}
QPushButton[variant="guideGhost"]:focus {{ border: 2px solid #F5C16C; }}
"""
